"""
Vacancy Rate Loader.

Loads vacancy rate data into the database with upsert logic.
"""
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.suburb import Suburb
from app.models.vacancy_rate import VacancyRate
from etl.loaders.base import BaseLoader, LoadResult
from etl.monitoring import ETLLogger

logger = logging.getLogger(__name__)


class VacancyRateLoader(BaseLoader):
    """
    Loader for vacancy rate data.

    Handles insertion and updates of vacancy rates with:
    - Upsert on (suburb_id, period_year, period_month)
    - Trend tracking
    - Data quality validation
    """

    def __init__(self, **kwargs):
        """Initialize vacancy rate loader."""
        super().__init__(**kwargs)
        self._suburb_cache: Dict[str, Optional[str]] = {}

    def get_table_name(self) -> str:
        """Get the target table name."""
        return "vacancy_rates"

    def get_conflict_columns(self) -> List[str]:
        """Get columns to check for conflicts."""
        return ["suburb_id", "period_year", "period_month"]

    async def validate_record(self, record: Dict[str, Any]) -> bool:
        """Validate a vacancy rate record."""
        # Must have suburb reference
        if not record.get("suburb_id") and not (record.get("suburb") and record.get("state")):
            return False

        # Must have period
        if not record.get("period_year"):
            return False

        # Validate vacancy rate
        vacancy_rate = record.get("vacancy_rate")
        if vacancy_rate is not None:
            if not (0 <= vacancy_rate <= 20):  # Allow 0-20% range
                logger.warning(f"Vacancy rate out of range: {vacancy_rate}")
                return False

        return True

    def prepare_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare a vacancy rate record for database insertion."""
        return {
            "id": record.get("id"),  # Only for updates
            "suburb_id": record.get("suburb_id"),
            "period_year": record.get("period_year"),
            "period_month": record.get("period_month"),
            # Vacancy rates
            "vacancy_rate": record.get("vacancy_rate"),
            "vacancy_rate_house": record.get("vacancy_rate_house"),
            "vacancy_rate_unit": record.get("vacancy_rate_unit"),
            # Additional data
            "total_rental_stock": record.get("total_rental_stock"),
            "vacant_properties": record.get("vacant_properties"),
            # Trend data
            "vacancy_trend": record.get("vacancy_trend", "stable"),
            "change_percent": record.get("change_percent"),
            # Source
            "data_source": record.get("source", "unknown"),
            # Timestamps
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }

    async def _insert_batch(
        self,
        session: AsyncSession,
        records: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """Insert a batch of vacancy rates."""
        inserted = 0
        updated = 0
        skipped = 0

        for record in records:
            try:
                # Resolve suburb_id if not provided
                if not record.get("suburb_id"):
                    suburb_id = await self._resolve_suburb_id(
                        session,
                        record.get("suburb"),
                        record.get("state"),
                    )
                    if not suburb_id:
                        logger.warning(
                            f"Could not resolve suburb: {record.get('suburb')}, "
                            f"{record.get('state')}"
                        )
                        skipped += 1
                        continue
                    record["suburb_id"] = suburb_id

                # Check if vacancy rate exists
                existing = await session.execute(
                    select(VacancyRate).where(
                        VacancyRate.suburb_id == record.get("suburb_id"),
                        VacancyRate.period_year == record.get("period_year"),
                        VacancyRate.period_month == record.get("period_month"),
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
                    new_record = VacancyRate(
                        **{k: v for k, v in record.items() if v is not None}
                    )
                    session.add(new_record)
                    inserted += 1

            except Exception as e:
                logger.error(f"Failed to upsert vacancy rate: {e}")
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

        result = await session.execute(
            select(Suburb.id).where(
                Suburb.name == suburb_name,
                Suburb.state == state,
            )
        )
        suburb_id = result.scalar_one_or_none()

        self._suburb_cache[cache_key] = suburb_id
        return suburb_id

    async def get_latest_vacancy_rate(
        self,
        session: AsyncSession,
        suburb_id: str,
    ) -> Optional[VacancyRate]:
        """
        Get the latest vacancy rate for a suburb.

        Args:
            session: Database session
            suburb_id: Suburb ID

        Returns:
            Latest VacancyRate or None
        """
        stmt = (
            select(VacancyRate)
            .where(VacancyRate.suburb_id == suburb_id)
            .order_by(VacancyRate.period_year.desc(), VacancyRate.period_month.desc())
            .limit(1)
        )

        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def calculate_vacancy_trends(
        self,
        session: AsyncSession,
        suburb_id: str,
        periods: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Calculate vacancy rate trends for a suburb.

        Args:
            session: Database session
            suburb_id: Suburb ID
            periods: Number of periods to analyze

        Returns:
            List of trend data points
        """
        stmt = (
            select(VacancyRate)
            .where(VacancyRate.suburb_id == suburb_id)
            .order_by(VacancyRate.period_year.desc(), VacancyRate.period_month.desc())
            .limit(periods)
        )

        result = await session.execute(stmt)
        records = list(result.scalars().all())

        trends = []
        for i, record in enumerate(records):
            trend = "stable"
            if i < len(records) - 1:
                prev_rate = records[i + 1].vacancy_rate
                curr_rate = record.vacancy_rate

                if curr_rate and prev_rate:
                    diff = curr_rate - prev_rate
                    if diff > 0.5:
                        trend = "rising"
                    elif diff < -0.5:
                        trend = "falling"

            trends.append({
                "period_year": record.period_year,
                "period_month": record.period_month,
                "vacancy_rate": record.vacancy_rate,
                "trend": trend,
            })

        return trends
