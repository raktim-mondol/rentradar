"""
Vacancy Rate Transformer.

Transforms vacancy rate data from various sources into standardized format.
"""
import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from etl.transformers.base import BaseTransformer, TransformResult
from etl.utils.date_utils import get_current_quarter, get_period_identifier

logger = logging.getLogger(__name__)


class VacancyRateTransformer(BaseTransformer):
    """
    Transformer for vacancy rate data.

    Normalizes vacancy rate data from different sources and calculates
    derived metrics like vacancy trends.
    """

    def __init__(self, strict_mode: bool = False):
        """Initialize vacancy rate transformer."""
        super().__init__(strict_mode)

    def transform(self, raw_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Transform raw vacancy rate data into standard format.

        Args:
            raw_data: Raw vacancy rate data from source

        Returns:
            Transformed vacancy rate data or None if invalid
        """
        try:
            source = raw_data.get("source", "unknown")

            # Extract suburb/state info
            suburb = self.normalize_suburb_name(raw_data.get("suburb") or raw_data.get("suburb_name", ""))
            state = self.normalize_state(raw_data.get("state", ""))

            # Extract vacancy rate
            vacancy_rate = self._extract_vacancy_rate(raw_data)
            if vacancy_rate is None:
                self.logger.warning(f"No vacancy rate found in data")
                return None

            # Extract period information
            period_info = self._extract_period_info(raw_data)

            # Build transformed vacancy rate data
            transformed = {
                "source": source,
                "suburb": suburb,
                "state": state,
                "postcode": self.normalize_postcode(raw_data.get("postcode")),
                # Period
                "period_year": period_info.get("year"),
                "period_month": period_info.get("month"),
                "period_quarter": period_info.get("quarter"),
                "period_identifier": period_info.get("identifier"),
                # Vacancy data
                "vacancy_rate": vacancy_rate,
                "vacancy_rate_house": self.clean_float(raw_data.get("vacancy_rate_house")),
                "vacancy_rate_unit": self.clean_float(raw_data.get("vacancy_rate_unit")),
                # Additional metrics
                "total_rental_stock": self.clean_int(raw_data.get("total_rental_stock")),
                "vacant_properties": self.clean_int(raw_data.get("vacant_properties")),
                # Trend data
                "vacancy_trend": raw_data.get("vacancy_trend", "stable"),
                "change_percent": self.clean_float(raw_data.get("change_percent")),
                "change_from_previous": self.clean_float(raw_data.get("change_from_previous")),
                # Metadata
                "scraped_at": raw_data.get("scraped_at", datetime.now().isoformat()),
                "_raw": raw_data if not self.strict_mode else None,
            }

            return transformed

        except Exception as e:
            self.logger.error(f"Failed to transform vacancy rate data: {e}", exc_info=True)
            if self.strict_mode:
                raise
            return None

    def _extract_vacancy_rate(self, raw_data: Dict[str, Any]) -> Optional[float]:
        """Extract and normalize vacancy rate."""
        # Check various possible field names
        vacancy_rate = (
            raw_data.get("vacancy_rate") or
            raw_data.get("vacancyRate") or
            raw_data.get("rate") or
            raw_data.get("vacancy")
        )

        if vacancy_rate is None:
            return None

        # Normalize to percentage
        rate = self.clean_float(vacancy_rate)
        if rate:
            # If rate is expressed as decimal (e.g., 0.025), convert to percentage
            if rate < 1:
                rate = rate * 100

        return rate

    def _extract_period_info(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract period information for the vacancy data."""
        # Try explicit period fields
        year = self.clean_int(raw_data.get("period_year") or raw_data.get("year"))
        month = self.clean_int(raw_data.get("period_month") or raw_data.get("month"))
        quarter = self.clean_int(raw_data.get("period_quarter") or raw_data.get("quarter"))

        # If no explicit period, try to parse from date string
        if not year:
            date_str = raw_data.get("date") or raw_data.get("period_date")
            if date_str:
                parsed_date = self.clean_date(date_str)
                if parsed_date:
                    year = parsed_date.year
                    month = parsed_date.month

        # Default to current period if nothing specified
        if not year:
            today = date.today()
            year = today.year
            month = today.month

        # Calculate quarter if not specified
        if not quarter and month:
            if month >= 7:
                quarter = (month - 7) // 3 + 1
            else:
                quarter = (month + 5) // 3 + 1

        # Generate period identifier
        if quarter:
            period_id = f"{year}-Q{quarter}"
        elif month:
            period_id = f"{year}-{month:02d}"
        else:
            period_id = str(year)

        return {
            "year": year,
            "month": month,
            "quarter": quarter,
            "identifier": period_id,
        }

    def calculate_vacancy_trend(
        self,
        current_rate: float,
        historical_rates: List[float],
    ) -> str:
        """
        Calculate vacancy trend based on historical data.

        Args:
            current_rate: Current vacancy rate
            historical_rates: List of previous vacancy rates (most recent first)

        Returns:
            Trend: 'rising', 'falling', 'stable'
        """
        if not historical_rates:
            return "stable"

        recent_rate = historical_rates[0]

        # Use 0.5% threshold for trend determination
        threshold = 0.5

        if current_rate > recent_rate + threshold:
            return "rising"
        elif current_rate < recent_rate - threshold:
            return "falling"
        else:
            return "stable"

    def create_db_record(
        self,
        transformed_data: Dict[str, Any],
        suburb_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create database record format from transformed data.

        Args:
            transformed_data: Transformed vacancy rate data
            suburb_id: Optional database suburb ID

        Returns:
            Database record
        """
        return {
            "suburb_id": suburb_id,
            "period_year": transformed_data.get("period_year"),
            "period_month": transformed_data.get("period_month"),
            "vacancy_rate": transformed_data.get("vacancy_rate"),
            "vacancy_rate_house": transformed_data.get("vacancy_rate_house"),
            "vacancy_rate_unit": transformed_data.get("vacancy_rate_unit"),
            "data_source": transformed_data.get("source"),
            "scraped_at": transformed_data.get("scraped_at"),
        }

    def calculate_market_tightness(
        self,
        vacancy_rate: float,
    ) -> str:
        """
        Classify market tightness based on vacancy rate.

        Args:
            vacancy_rate: Vacancy rate percentage

        Returns:
            Market classification: 'tight', 'balanced', 'oversupplied'
        """
        if vacancy_rate < 2.0:
            return "tight"
        elif vacancy_rate < 3.0:
            return "balanced"
        else:
            return "oversupplied"

    def calculate_rent_pressure(
        self,
        vacancy_rate: float,
        vacancy_trend: str = "stable",
    ) -> str:
        """
        Estimate rent pressure based on vacancy rate and trend.

        Args:
            vacancy_rate: Current vacancy rate
            vacancy_trend: Trend direction

        Returns:
            Pressure level: 'high', 'moderate', 'low'
        """
        # High rent pressure = low vacancy + rising trend
        if vacancy_rate < 2.0 or (vacancy_rate < 2.5 and vacancy_trend == "falling"):
            return "high"
        elif vacancy_rate < 3.0 and vacancy_trend in ("falling", "stable"):
            return "moderate"
        else:
            return "low"
