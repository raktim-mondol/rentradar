"""
Suburb Loader.

Loads suburb data into the database with upsert logic.
"""
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from datetime import datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.suburb import Suburb
from etl.loaders.base import BaseLoader, LoadResult
from etl.monitoring import ETLLogger

logger = logging.getLogger(__name__)


class SuburbLoader(BaseLoader):
    """
    Loader for suburb data.

    Handles insertion and updates of suburb information with:
    - Upsert on (name, state)
    - Geographic data support
    - Region classification
    """

    def __init__(self, **kwargs):
        """Initialize suburb loader."""
        super().__init__(**kwargs)

    def get_table_name(self) -> str:
        """Get the target table name."""
        return "suburbs"

    def get_conflict_columns(self) -> List[str]:
        """Get columns to check for conflicts."""
        return ["name", "state"]

    async def validate_record(self, record: Dict[str, Any]) -> bool:
        """Validate a suburb record."""
        if not record.get("name"):
            return False

        if not record.get("state"):
            return False

        # Validate state code
        valid_states = {"NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"}
        if record.get("state", "").upper() not in valid_states:
            logger.warning(f"Invalid state: {record.get('state')}")
            return False

        return True

    def prepare_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare a suburb record for database insertion."""
        return {
            "id": record.get("id"),  # Only for updates
            "name": record.get("name"),
            "state": record.get("state"),
            "postcode": record.get("postcode"),
            "country": record.get("country", "AU"),
            # Coordinates
            "latitude": record.get("latitude"),
            "longitude": record.get("longitude"),
            # Boundaries
            "boundary_geojson": record.get("boundary_geojson"),
            # Region classifications
            "region": record.get("region"),
            "lga": record.get("lga"),
            "sa4": record.get("sa4"),
            "sa3": record.get("sa3"),
            "sa2": record.get("sa2"),
            # Distance from CBD
            "distance_from_cbd_km": record.get("distance_from_cbd_km"),
            # Metadata
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }

    async def _insert_batch(
        self,
        session: AsyncSession,
        records: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """Insert a batch of suburbs."""
        inserted = 0
        updated = 0
        skipped = 0

        for record in records:
            try:
                # Check if suburb exists
                existing = await session.execute(
                    select(Suburb).where(
                        Suburb.name == record.get("name"),
                        Suburb.state == record.get("state"),
                    )
                )
                existing_suburb = existing.scalar_one_or_none()

                if existing_suburb:
                    # Update existing suburb
                    for key, value in record.items():
                        if key not in ("id", "created_at") and value is not None:
                            setattr(existing_suburb, key, value)
                    existing_suburb.updated_at = datetime.now()
                    updated += 1
                else:
                    # Insert new suburb
                    new_suburb = Suburb(**{k: v for k, v in record.items() if v is not None})
                    session.add(new_suburb)
                    inserted += 1

            except Exception as e:
                logger.error(f"Failed to upsert suburb {record.get('name')}: {e}")
                skipped += 1

        return {"inserted": inserted, "updated": updated, "skipped": skipped}

    async def get_suburb_by_name(
        self,
        session: AsyncSession,
        name: str,
        state: str,
    ) -> Optional[Suburb]:
        """
        Get a suburb by name and state.

        Args:
            session: Database session
            name: Suburb name
            state: State code

        Returns:
            Suburb or None
        """
        result = await session.execute(
            select(Suburb).where(
                Suburb.name == name,
                Suburb.state == state,
            )
        )
        return result.scalar_one_or_none()

    async def find_suburbs_in_state(
        self,
        session: AsyncSession,
        state: str,
        limit: Optional[int] = None,
    ) -> List[Suburb]:
        """
        Find all suburbs in a state.

        Args:
            session: Database session
            state: State code
            limit: Optional limit

        Returns:
            List of suburbs
        """
        stmt = select(Suburb).where(Suburb.state == state)

        if limit:
            stmt = stmt.limit(limit)

        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def bulk_update_coordinates(
        self,
        session: AsyncSession,
        suburb_updates: List[Dict[str, Any]],
    ) -> int:
        """
        Bulk update suburb coordinates.

        Args:
            session: Database session
            suburb_updates: List of {suburb_id, latitude, longitude}

        Returns:
            Number of suburbs updated
        """
        updated = 0

        for update_data in suburb_updates:
            stmt = (
                update(Suburb)
                .where(Suburb.id == update_data.get("suburb_id"))
                .values(
                    latitude=update_data.get("latitude"),
                    longitude=update_data.get("longitude"),
                    updated_at=datetime.now(),
                )
            )
            result = await session.execute(stmt)
            updated += result.rowcount

        return updated
