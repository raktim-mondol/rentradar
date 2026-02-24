"""
Property service for property-related business logic.
"""
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.schemas.property import PropertyCreate, PropertySearchQuery, PropertyUpdate
from app.core.redis import RedisCache, property_cache_key
from app.models.property import Property, PropertyImage


class PropertyService:
    """Service for property-related operations."""

    def __init__(self, session: AsyncSession, cache: RedisCache):
        self.session = session
        self.cache = cache

    async def get_by_id(self, property_id: str | uuid.UUID) -> Optional[Property]:
        """
        Get property by ID.

        Args:
            property_id: Property ID

        Returns:
            Property or None
        """
        result = await self.session.execute(
            select(Property)
            .options(selectinload(Property.images))
            .where(Property.id == property_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_cached(self, property_id: str | uuid.UUID) -> Optional[Property]:
        """
        Get property by ID with caching.

        Args:
            property_id: Property ID

        Returns:
            Property or None
        """
        cache_key = property_cache_key(str(property_id))
        cached = await self.cache.get_json(cache_key)

        if cached:
            property_obj = Property(**cached)
            self.session.add(property_obj)
            return property_obj

        property_obj = await self.get_by_id(property_id)

        if property_obj:
            await self.cache.set(cache_key, property_obj.model_dump_json(), ttl=1800)

        return property_obj

    async def create(
        self,
        data: PropertyCreate,
        user_id: Optional[str | uuid.UUID] = None,
    ) -> Property:
        """
        Create a new property.

        Args:
            data: Property creation data
            user_id: Optional user ID

        Returns:
            Created property
        """
        property_obj = Property(**data.model_dump(), user_id=user_id)

        self.session.add(property_obj)
        await self.session.commit()
        await self.session.refresh(property_obj)

        return property_obj

    async def update(
        self,
        property_obj: Property,
        data: PropertyUpdate,
    ) -> Property:
        """
        Update property data.

        Args:
            property_obj: Property to update
            data: Update data

        Returns:
            Updated property
        """
        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            if hasattr(property_obj, field) and value is not None:
                setattr(property_obj, field, value)

        await self.session.commit()
        await self.session.refresh(property_obj)

        # Invalidate cache
        await self.cache.delete(property_cache_key(str(property_obj.id)))

        return property_obj

    async def delete(self, property_obj: Property) -> None:
        """
        Delete a property.

        Args:
            property_obj: Property to delete
        """
        await self.session.delete(property_obj)
        await self.session.commit()

        # Invalidate cache
        await self.cache.delete(property_cache_key(str(property_obj.id)))

    async def list_by_user(
        self,
        user_id: str | uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[Property]:
        """
        List properties for a user.

        Args:
            user_id: User ID
            offset: Query offset
            limit: Query limit

        Returns:
            List of properties
        """
        result = await self.session.execute(
            select(Property)
            .where(Property.user_id == user_id)
            .order_by(Property.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def search(
        self,
        query: PropertySearchQuery,
        offset: int = 0,
        limit: int = 20,
    ) -> list[Property]:
        """
        Search properties with filters.

        Args:
            query: Search query
            offset: Query offset
            limit: Query limit

        Returns:
            List of matching properties
        """
        stmt = select(Property)

        if query.suburb:
            stmt = stmt.where(Property.suburb.ilike(f"%{query.suburb}%"))

        if query.state:
            stmt = stmt.where(Property.state == query.state)

        if query.postcode:
            stmt = stmt.where(Property.postcode == query.postcode)

        if query.property_types:
            stmt = stmt.where(Property.property_type.in_(query.property_types))

        if query.min_bedrooms:
            stmt = stmt.where(Property.bedrooms >= query.min_bedrooms)

        if query.max_bedrooms:
            stmt = stmt.where(Property.bedrooms <= query.max_bedrooms)

        if query.min_price:
            stmt = stmt.where(Property.price >= query.min_price)

        if query.max_price:
            stmt = stmt.where(Property.price <= query.max_price)

        if query.status:
            stmt = stmt.where(Property.status == query.status)

        stmt = stmt.order_by(Property.created_at.desc()).offset(offset).limit(limit)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def add_image(
        self,
        property_obj: Property,
        url: str,
        position: int = 0,
        is_primary: bool = False,
        caption: Optional[str] = None,
    ) -> PropertyImage:
        """
        Add an image to a property.

        Args:
            property_obj: Property to add image to
            url: Image URL
            position: Image position
            is_primary: Whether this is the primary image
            caption: Optional caption

        Returns:
            Created image
        """
        # If this is primary, unset other primary images
        if is_primary:
            for img in property_obj.images:
                img.is_primary = False

        image = PropertyImage(
            property_id=property_obj.id,
            url=url,
            position=position,
            is_primary=is_primary,
            caption=caption,
        )

        self.session.add(image)
        await self.session.commit()
        await self.session.refresh(image)

        # Invalidate cache
        await self.cache.delete(property_cache_key(str(property_obj.id)))

        return image
