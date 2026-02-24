"""
User service for user-related business logic.
"""
import json
import uuid
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.user import UserCreate, UserPreferenceUpdate
from app.core.redis import (
    RedisCache,
    subscription_cache_key,
    user_cache_key,
)
from app.core.security import (
    get_password_hash,
    verify_password,
)
from app.models.user import User, UserPreference


class UserService:
    """Service for user-related operations."""

    def __init__(self, session: AsyncSession, cache: RedisCache):
        self.session = session
        self.cache = cache

    async def get_by_id(self, user_id: str | uuid.UUID) -> Optional[User]:
        """
        Get user by ID.

        Args:
            user_id: User ID

        Returns:
            User or None
        """
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_cached(self, user_id: str | uuid.UUID) -> Optional[User]:
        """
        Get user by ID with caching.

        Args:
            user_id: User ID

        Returns:
            User or None
        """
        cache_key = user_cache_key(str(user_id))
        cached = await self.cache.get_json(cache_key)

        if cached:
            user = User(**cached)
            # Attach to session for relationship access
            self.session.add(user)
            return user

        user = await self.get_by_id(user_id)

        if user:
            await self.cache.set(cache_key, user.model_dump_json(), ttl=3600)

        return user

    async def get_by_email(self, email: str) -> Optional[User]:
        """
        Get user by email.

        Args:
            email: User email

        Returns:
            User or None
        """
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def create(self, data: UserCreate) -> User:
        """
        Create a new user.

        Args:
            data: User creation data

        Returns:
            Created user
        """
        hashed_password = get_password_hash(data.password)

        user = User(
            email=data.email,
            hashed_password=hashed_password,
            full_name=data.full_name,
            phone=data.phone,
            is_active=True,
            is_verified=False,
        )

        self.session.add(user)
        await self.session.flush()

        # Create default preferences
        preferences = UserPreference(user_id=user.id)
        self.session.add(preferences)

        await self.session.commit()
        await self.session.refresh(user)

        return user

    async def update(self, user: User, data: dict) -> User:
        """
        Update user data.

        Args:
            user: User to update
            data: Update data

        Returns:
            Updated user
        """
        for field, value in data.items():
            if hasattr(user, field) and value is not None:
                setattr(user, field, value)

        await self.session.commit()
        await self.session.refresh(user)

        # Invalidate cache
        await self.cache.delete(user_cache_key(str(user.id)))

        return user

    async def update_password(
        self, user: User, current_password: str, new_password: str
    ) -> bool:
        """
        Update user password.

        Args:
            user: User to update
            current_password: Current password
            new_password: New password

        Returns:
            True if successful
        """
        if not verify_password(current_password, user.hashed_password):
            return False

        user.hashed_password = get_password_hash(new_password)
        await self.session.commit()

        # Invalidate cache
        await self.cache.delete(user_cache_key(str(user.id)))

        return True

    async def update_last_login(self, user: User) -> None:
        """
        Update user's last login timestamp.

        Args:
            user: User to update
        """
        from datetime import datetime, timezone

        user.last_login_at = datetime.now(timezone.utc)
        await self.session.commit()

    async def verify_email(self, user: User) -> None:
        """
        Mark user email as verified.

        Args:
            user: User to verify
        """
        user.is_verified = True
        await self.session.commit()

        # Invalidate cache
        await self.cache.delete(user_cache_key(str(user.id)))

    async def get_preferences(self, user_id: str | uuid.UUID) -> Optional[UserPreference]:
        """
        Get user preferences.

        Args:
            user_id: User ID

        Returns:
            User preferences or None
        """
        result = await self.session.execute(
            select(UserPreference).where(UserPreference.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def update_preferences(
        self,
        user_id: str | uuid.UUID,
        data: UserPreferenceUpdate,
    ) -> UserPreference:
        """
        Update user preferences.

        Args:
            user_id: User ID
            data: Preference update data

        Returns:
            Updated preferences
        """
        preferences = await self.get_preferences(user_id)

        if not preferences:
            preferences = UserPreference(user_id=user_id)
            self.session.add(preferences)

        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            if hasattr(preferences, field):
                setattr(preferences, field, value)

        await self.session.commit()
        await self.session.refresh(preferences)

        return preferences

    async def delete(self, user: User) -> None:
        """
        Soft delete user by deactivating.

        Args:
            user: User to delete
        """
        user.is_active = False
        await self.session.commit()

        # Invalidate cache
        await self.cache.delete(user_cache_key(str(user.id)))
