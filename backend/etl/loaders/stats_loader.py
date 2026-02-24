"""
Suburb Statistics Loader.

Loads suburb statistics data into the database with upsert logic.
"""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.suburb import SuburbStats
from etl.loaders.base import BaseLoader, LoadResult
from etl.loaders.vacancy_loader import VacancyRateLoader

logger = logging.getLogger(__name__)


class SuburbStatsLoader(BaseLoader):
    """
    Loader for suburb statistics data.

    Handles insertion and updates of suburb statistics with:
    - Upsert on (suburb_id, period_year, period_month)
    - Time-series data support
    - Derived metrics calculation
    """

    def __init__(self, **kwargs):
        """Initialize suburb stats loader."""
        super().__init__(**kwargs)
        self._suburb_cache: Dict[str, Optional[str]] = {}
        self.vacancy_loader = VacancyRateLoader()

    def get_table_name(self) -> str:
        """Get the target table name."""
        return "suburb_stats"

    def get_conflict_columns(self) -> List[str]:
        """Get columns to check for conflicts."""
        return ["suburb_id", "period_year", "period_month"]

    async def validate_record(self, record: Dict[str, Any]) -> bool:
        """Validate a suburb stats record."""
        # Must have suburb reference
        if not record.get("suburb_id") and not (record.get("suburb_name") and record.get("state")):
            return False

        # Must have period year
        if not record.get("period_year"):
            return False

        return True

    def prepare_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare a suburb stats record for database insertion."""
        # Calculate scores if not provided
        if not record.get("market_score"):
            record["market_score"] = self._calculate_market_score(record)

        if not record.get("affordability_score"):
            record["affordability_score"] = self._calculate_affordability_score(record)

        if not record.get("growth_potential_score"):
            record["growth_potential_score"] = self._calculate_growth_score(record)

        return {
            "id": record.get("id"),
            "suburb_id": record.get("suburb_id"),
            "period_year": record.get("period_year"),
            "period_month": record.get("period_month"),
            # Population
            "population": record.get("population"),
            "households": record.get("households"),
            # Rental metrics
            "median_rent": record.get("median_rent"),
            "median_rent_house": record.get("median_rent_house"),
            "median_rent_unit": record.get("median_rent_unit"),
            # Sales metrics
            "median_sale_price": record.get("median_sale_price"),
            "median_sale_price_house": record.get("median_sale_price_house"),
            "median_sale_price_unit": record.get("median_sale_price_unit"),
            # Yield
            "gross_rental_yield": record.get("gross_rental_yield"),
            # Growth
            "rental_growth_12m": record.get("rental_growth_12m"),
            "price_growth_12m": record.get("price_growth_12m"),
            # Inventory
            "total_listings": record.get("total_listings"),
            "days_on_market": record.get("days_on_market"),
            # Affordability
            "rent_to_income_ratio": record.get("rent_to_income_ratio"),
            # Scores
            "market_score": record.get("market_score"),
            "affordability_score": record.get("affordability_score"),
            "growth_potential_score": record.get("growth_potential_score"),
            # Timestamps
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }

    async def _insert_batch(
        self,
        session: AsyncSession,
        records: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """Insert a batch of suburb stats."""
        inserted = 0
        updated = 0
        skipped = 0

        for record in records:
            try:
                # Resolve suburb_id if not provided
                if not record.get("suburb_id"):
                    suburb_id = await self._resolve_suburb_id(
                        session,
                        record.get("suburb_name"),
                        record.get("state"),
                    )
                    if not suburb_id:
                        logger.warning(
                            f"Could not resolve suburb: {record.get('suburb_name')}, "
                            f"{record.get('state')}"
                        )
                        skipped += 1
                        continue
                    record["suburb_id"] = suburb_id

                # Check if stats exist
                existing = await session.execute(
                    select(SuburbStats).where(
                        SuburbStats.suburb_id == record.get("suburb_id"),
                        SuburbStats.period_year == record.get("period_year"),
                        SuburbStats.period_month == record.get("period_month"),
                    )
                )
                existing_record = existing.scalar_one_or_none()

                if existing_record:
                    # Update existing record
                    for key, value in record.items():
                        if key not in ("id", "created_at", "suburb_id") and value is not None:
                            setattr(existing_record, key, value)
                    existing_record.updated_at = datetime.now()
                    updated += 1
                else:
                    # Insert new record
                    new_record = SuburbStats(
                        **{k: v for k, v in record.items() if v is not None}
                    )
                    session.add(new_record)
                    inserted += 1

            except Exception as e:
                logger.error(f"Failed to upsert suburb stats: {e}")
                skipped += 1

        return {"inserted": inserted, "updated": updated, "skipped": skipped}

    async def _resolve_suburb_id(
        self,
        session: AsyncSession,
        suburb_name: str,
        state: str,
    ) -> Optional[str]:
        """Resolve suburb ID from name and state."""
        cache_key = f"{suburb_name}_{state}"

        if cache_key in self._suburb_cache:
            return self._suburb_cache[cache_key]

        from app.models.suburb import Suburb

        result = await session.execute(
            select(Suburb.id).where(
                Suburb.name == suburb_name,
                Suburb.state == state,
            )
        )
        suburb_id = result.scalar_one_or_none()

        self._suburb_cache[cache_key] = suburb_id
        return suburb_id

    def _calculate_market_score(self, record: Dict[str, Any]) -> Optional[float]:
        """Calculate overall market score (0-100)."""
        scores = []

        # Days on market score (lower is better, 0-60 day range)
        dom = record.get("days_on_market")
        if dom:
            dom_score = max(0, 100 - (dom * 100 / 60))
            scores.append(dom_score)

        # Yield score (2-8% range)
        yield_val = record.get("gross_rental_yield")
        if yield_val:
            yield_score = min(100, max(0, (yield_val - 2) * 100 / 6))
            scores.append(yield_score)

        # Growth score
        growth = record.get("rental_growth_12m")
        if growth:
            growth_score = min(100, max(0, (growth + 5) * 10))  # -5% to +5% range
            scores.append(growth_score)

        return sum(scores) / len(scores) if scores else None

    def _calculate_affordability_score(self, record: Dict[str, Any]) -> Optional[float]:
        """Calculate affordability score (0-100)."""
        median_rent = record.get("median_rent")
        median_income = record.get("median_income")

        if not median_rent or not median_income:
            return None

        # Calculate rent-to-income ratio
        weekly_rent = median_rent
        annual_rent = weekly_rent * 52
        annual_income = median_income
        ratio = (annual_rent / annual_income) * 100 if annual_income else 0

        # Score: <20% = 100, >40% = 0
        if ratio <= 20:
            return 100
        elif ratio >= 40:
            return 0
        else:
            return 100 - ((ratio - 20) * 5)

    def _calculate_growth_score(self, record: Dict[str, Any]) -> Optional[float]:
        """Calculate growth potential score (0-100)."""
        scores = []

        # Rental growth score
        rental_growth = record.get("rental_growth_12m")
        if rental_growth:
            growth_score = min(100, max(0, (rental_growth + 5) * 10))
            scores.append(growth_score)

        # Price growth score
        price_growth = record.get("price_growth_12m")
        if price_growth:
            growth_score = min(100, max(0, (price_growth + 5) * 10))
            scores.append(growth_score)

        # Yield contribution
        yield_val = record.get("gross_rental_yield")
        if yield_val:
            yield_score = min(100, max(0, (yield_val - 2) * 100 / 6))
            scores.append(yield_score * 0.5)  # Weighted lower

        return sum(scores) / len(scores) if scores else None

    async def get_latest_stats(
        self,
        session: AsyncSession,
        suburb_id: str,
    ) -> Optional[SuburbStats]:
        """Get the latest statistics for a suburb."""
        stmt = (
            select(SuburbStats)
            .where(SuburbStats.suburb_id == suburb_id)
            .order_by(
                SuburbStats.period_year.desc(),
                SuburbStats.period_month.desc().nullsfirst()
            )
            .limit(1)
        )

        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_historical_stats(
        self,
        session: AsyncSession,
        suburb_id: str,
        months: int = 12,
    ) -> List[SuburbStats]:
        """Get historical statistics for a suburb."""
        stmt = (
            select(SuburbStats)
            .where(SuburbStats.suburb_id == suburb_id)
            .order_by(SuburbStats.period_year.desc(), SuburbStats.period_month.desc())
            .limit(months)
        )

        result = await session.execute(stmt)
        return list(result.scalars().all())
