"""
Suburb Data Transformer.

Transforms suburb profile and demographic data into standardized format.
"""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from etl.transformers.base import BaseTransformer, TransformResult

logger = logging.getLogger(__name__)


class SuburbTransformer(BaseTransformer):
    """
    Transformer for suburb profile data.

    Normalizes suburb data from various sources including demographic,
    market, and geographic information.
    """

    def __init__(self, strict_mode: bool = False):
        """Initialize suburb transformer."""
        super().__init__(strict_mode)

    def transform(self, raw_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Transform raw suburb data into standard format.

        Args:
            raw_data: Raw suburb data from source

        Returns:
            Transformed suburb data or None if invalid
        """
        try:
            source = raw_data.get("source", "unknown")

            # Extract basic info
            name = self.normalize_suburb_name(raw_data.get("name") or raw_data.get("suburb", ""))
            state = self.normalize_state(raw_data.get("state", ""))

            if not name or not state:
                self.logger.warning(f"Missing suburb name or state")
                return None

            # Extract coordinates
            lat = self.clean_float(raw_data.get("latitude"))
            lon = self.clean_float(raw_data.get("longitude"))

            # Extract demographic data
            demographics = self._extract_demographics(raw_data)

            # Extract market data
            market = self._extract_market_data(raw_data)

            # Build transformed suburb data
            transformed = {
                "external_id": raw_data.get("external_id", f"{source}_{name}_{state}"),
                "source": source,
                "name": name,
                "state": state,
                "postcode": self.normalize_postcode(raw_data.get("postcode")),
                "country": "AU",
                # Coordinates
                "latitude": lat,
                "longitude": lon,
                # Boundaries
                "boundary_geojson": raw_data.get("boundary_geojson"),
                # Region classifications
                "region": self.clean_string(raw_data.get("region")),
                "lga": self.clean_string(raw_data.get("lga")),
                "sa4": self.clean_string(raw_data.get("sa4")),
                "sa3": self.clean_string(raw_data.get("sa3")),
                "sa2": self.clean_string(raw_data.get("sa2")),
                # Distance from CBD (calculated if coordinates available)
                "distance_from_cbd_km": raw_data.get("distance_from_cbd_km"),
                # Demographics
                "population": self.clean_int(raw_data.get("population")),
                "households": self.clean_int(raw_data.get("households")),
                "median_age": self.clean_float(raw_data.get("median_age")),
                "median_income": self.clean_int(raw_data.get("median_income")),
                # Market data
                "median_rent": self.clean_int(market.get("median_rent")),
                "median_rent_house": self.clean_int(market.get("median_rent_house")),
                "median_rent_unit": self.clean_int(market.get("median_rent_unit")),
                "median_sale_price": self.clean_int(market.get("median_sale_price")),
                "gross_rental_yield": self.clean_float(market.get("yield")),
                "days_on_market": self.clean_float(market.get("days_on_market")),
                # Additional info
                "scraped_at": raw_data.get("scraped_at", datetime.now().isoformat()),
                "_raw": raw_data if not self.strict_mode else None,
            }

            return transformed

        except Exception as e:
            self.logger.error(f"Failed to transform suburb data: {e}", exc_info=True)
            if self.strict_mode:
                raise
            return None

    def _extract_demographics(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract demographic information."""
        demographics = raw_data.get("demographics", raw_data.get("census", {}))

        return {
            "population": self.clean_int(demographics.get("population")),
            "households": self.clean_int(demographics.get("households")),
            "median_age": self.clean_float(demographics.get("median_age")),
            "median_income": self.clean_int(demographics.get("median_income")),
            "avg_household_size": self.clean_float(demographics.get("avg_household_size")),
        }

    def _extract_market_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract market statistics."""
        # Check various possible locations for market data
        market = raw_data.get("market", {})
        rental = raw_data.get("rental", {})
        stats = raw_data.get("statistics", {})

        return {
            "median_rent": (
                self.clean_int(market.get("median_price")) or
                self.clean_int(rental.get("median")) or
                self.clean_int(stats.get("median_rent"))
            ),
            "median_rent_house": self.clean_int(market.get("house_median_rent")),
            "median_rent_unit": self.clean_int(market.get("unit_median_rent")),
            "yield": (
                self.clean_float(market.get("yield")) or
                self.clean_float(rental.get("yield"))
            ),
            "days_on_market": (
                self.clean_float(market.get("days_on_market")) or
                self.clean_float(rental.get("days_on_market"))
            ),
            "clearance_rate": self.clean_float(market.get("clearance_rate")),
        }

    def calculate_suburb_score(
        self,
        suburb_data: Dict[str, Any],
    ) -> Optional[float]:
        """
        Calculate overall suburb score (0-100).

        Considers:
        - Affordability (inverse of median rent)
        - Yield (higher is better)
        - Days on market (lower is better)
        - Population growth (if available)

        Args:
            suburb_data: Transformed suburb data

        Returns:
            Score 0-100 or None if insufficient data
        """
        scores = []

        # Affordability score (inverse, normalized 0-100)
        median_rent = suburb_data.get("median_rent")
        if median_rent:
            # Assuming $300-1000 weekly range for scoring
            affordability = max(0, min(100, 100 - (median_rent - 300) * 100 / 700))
            scores.append(affordability)

        # Yield score (assuming 2-8% range)
        yield_val = suburb_data.get("gross_rental_yield")
        if yield_val:
            yield_score = max(0, min(100, (yield_val - 2) * 100 / 6))
            scores.append(yield_score)

        # Days on market score (inverse, assuming 10-60 days range)
        dom = suburb_data.get("days_on_market")
        if dom:
            dom_score = max(0, min(100, 100 - (dom - 10) * 100 / 50))
            scores.append(dom_score)

        if not scores:
            return None

        return sum(scores) / len(scores)

    def create_suburb_stats_record(
        self,
        suburb_data: Dict[str, Any],
        period_year: int,
        period_month: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Create a suburb statistics record for time-series tracking.

        Args:
            suburb_data: Transformed suburb data
            period_year: Year period
            period_month: Month period (optional)

        Returns:
            Suburb stats record
        """
        return {
            "suburb_name": suburb_data.get("name"),
            "state": suburb_data.get("state"),
            "period_year": period_year,
            "period_month": period_month,
            # Population
            "population": suburb_data.get("population"),
            "households": suburb_data.get("households"),
            # Rental metrics
            "median_rent": suburb_data.get("median_rent"),
            "median_rent_house": suburb_data.get("median_rent_house"),
            "median_rent_unit": suburb_data.get("median_rent_unit"),
            # Sales metrics
            "median_sale_price": suburb_data.get("median_sale_price"),
            # Yield
            "gross_rental_yield": suburb_data.get("gross_rental_yield"),
            # Growth (if available)
            "rental_growth_12m": suburb_data.get("rental_growth_12m"),
            # Inventory
            "days_on_market": suburb_data.get("days_on_market"),
            # Scores
            "market_score": self.calculate_suburb_score(suburb_data),
            # Source info
            "data_source": suburb_data.get("source"),
            "scraped_at": suburb_data.get("scraped_at"),
        }
