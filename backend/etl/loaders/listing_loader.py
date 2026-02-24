"""
Property Listing Loader.

Loads rental listings into the database with upsert logic.
"""
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.property import Property
from etl.loaders.base import BaseLoader, LoadResult
from etl.monitoring import ETLLogger

logger = logging.getLogger(__name__)


class ListingLoader(BaseLoader):
    """
    Loader for property rental listings.

    Handles insertion and updates of rental listings with:
    - Upsert on (external_id, external_source)
    - Related image loading
    - Status tracking
    """

    def __init__(self, **kwargs):
        """Initialize listing loader."""
        super().__init__(**kwargs)
        self._suburb_cache: Dict[str, Optional[str]] = {}

    def get_table_name(self) -> str:
        """Get the target table name."""
        return "properties"

    def get_conflict_columns(self) -> List[str]:
        """Get columns to check for conflicts."""
        return ["external_id", "source"]

    async def validate_record(self, record: Dict[str, Any]) -> bool:
        """Validate a listing record."""
        # Required fields
        if not record.get("external_id"):
            return False

        if not record.get("suburb"):
            return False

        if not record.get("state"):
            return False

        # Basic validation
        price = record.get("price")
        if price is not None and (price < 0 or price > 100000):
            logger.warning(f"Invalid price for listing {record.get('external_id')}")
            return False

        return True

    def prepare_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare a listing record for database insertion."""
        # Map source field
        source = record.get("external_source", record.get("source", "unknown"))

        return {
            "id": record.get("id"),  # Only for updates
            "external_id": record.get("external_id"),
            "source": source,
            "title": record.get("title"),
            "description": record.get("description"),
            "property_type": record.get("property_type", "other"),
            "status": record.get("status", "for_rent"),
            # Address
            "address_line1": record.get("address_line1"),
            "address_line2": record.get("address_line2"),
            "suburb": record.get("suburb"),
            "state": record.get("state"),
            "postcode": record.get("postcode"),
            "country": record.get("country", "AU"),
            # Coordinates
            "latitude": record.get("latitude"),
            "longitude": record.get("longitude"),
            # Pricing
            "price": record.get("price"),
            "price_display": record.get("price_display"),
            # Property details
            "bedrooms": record.get("bedrooms"),
            "bathrooms": record.get("bathrooms"),
            "parking_spaces": record.get("parking_spaces"),
            "land_size_sqm": record.get("land_size_sqm"),
            "building_size_sqm": record.get("building_size_sqm"),
            "year_built": record.get("year_built"),
            # Features
            "features": record.get("features", {}),
            "is_furnished": record.get("is_furnished", False),
            "is_pet_friendly": record.get("is_pet_friendly", False),
            # Availability
            "available_from": self._parse_date(record.get("available_from")),
            "lease_duration_months": record.get("lease_duration_months"),
            # Agent info
            "agent_name": record.get("agent_name"),
            "agent_email": record.get("agent_email"),
            "agent_phone": record.get("agent_phone"),
            "agency_name": record.get("agency_name"),
            # URLs
            "listing_url": record.get("listing_url"),
            "original_image_url": record.get("images", [{}])[0].get("url") if record.get("images") else None,
            # Tracking
            "scraped_at": self._parse_date(record.get("scraped_at")) or datetime.now(),
        }

    def _parse_date(self, date_value: Any) -> Optional[datetime]:
        """Parse a date value."""
        if date_value is None:
            return None

        if isinstance(date_value, datetime):
            return date_value

        if isinstance(date_value, str):
            from etl.utils.date_utils import parse_australian_date
            return parse_australian_date(date_value)

        return None

    async def _insert_batch(
        self,
        session: AsyncSession,
        records: List[Dict[str, Any]],
    ) -> Dict[str, int]:
        """Insert a batch of listings with SQLAlchemy models."""
        inserted = 0
        updated = 0
        skipped = 0

        for record in records:
            try:
                # Check if listing exists
                existing = await session.execute(
                    select(Property).where(
                        Property.external_id == record.get("external_id"),
                        Property.source == record.get("source"),
                    )
                )
                existing_listing = existing.scalar_one_or_none()

                if existing_listing:
                    # Update existing listing
                    for key, value in record.items():
                        if key != "id" and value is not None:
                            setattr(existing_listing, key, value)
                    updated += 1
                else:
                    # Insert new listing
                    new_listing = Property(**{k: v for k, v in record.items() if v is not None})
                    session.add(new_listing)
                    inserted += 1

                # Load images if present
                images = record.get("_raw", {}).get("images", [])
                if images and existing_listing:
                    await self._load_images(session, existing_listing.id, images)

            except Exception as e:
                logger.error(f"Failed to upert listing {record.get('external_id')}: {e}")
                skipped += 1

        return {"inserted": inserted, "updated": updated, "skipped": skipped}

    async def load_images_for_property(
        self,
        session: AsyncSession,
        property_id: str,
        images: List[Dict[str, Any]],
    ) -> None:
        """Load images for a property."""
        from app.models.property import PropertyImage

        # Delete existing images
        from sqlalchemy import delete
        await session.execute(
            delete(PropertyImage).where(PropertyImage.property_id == property_id)
        )

        for i, img_data in enumerate(images[:10]):  # Limit to 10 images
            image = PropertyImage(
                property_id=property_id,
                url=img_data.get("url"),
                thumbnail_url=img_data.get("thumbnail"),
                caption=img_data.get("caption"),
                position=i,
                is_primary=(i == 0),
            )
            session.add(image)

    async def get_suburb_id(
        self,
        session: AsyncSession,
        suburb_name: str,
        state: str,
    ) -> Optional[str]:
        """
        Get or create suburb ID.

        Args:
            session: Database session
            suburb_name: Suburb name
            state: State code

        Returns:
            Suburb ID or None
        """
        cache_key = f"{suburb_name}_{state}"

        if cache_key in self._suburb_cache:
            return self._suburb_cache[cache_key]

        # Try to find existing suburb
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

    async def mark_listings_as_rented(
        self,
        session: AsyncSession,
        listing_ids: List[str],
    ) -> int:
        """
        Mark listings as rented.

        Args:
            session: Database session
            listing_ids: List of listing IDs to update

        Returns:
            Number of listings updated
        """
        if not listing_ids:
            return 0

        stmt = (
            update(Property)
            .where(Property.id.in_(listing_ids))
            .values(status="rented")
        )

        result = await session.execute(stmt)
        return result.rowcount

    async def delete_old_listings(
        self,
        session: AsyncSession,
        source: str,
        days_old: int = 30,
    ) -> int:
        """
        Delete listings older than specified days.

        Args:
            session: Database session
            source: Data source
            days_old: Age threshold in days

        Returns:
            Number of listings deleted
        """
        cutoff = datetime.now() - timedelta(days=days_old)

        stmt = delete(Property).where(
            Property.source == source,
            Property.scraped_at < cutoff,
            Property.status.in_(["off_market", "rented"]),
        )

        result = await session.execute(stmt)
        return result.rowcount
