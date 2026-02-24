"""
User management endpoints.
"""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.common import MessageResponse, PaginatedResponse
from app.api.schemas.user import (
    UserPreferenceResponse,
    UserPreferenceUpdate,
    UserProfile,
    UserUpdate,
)
from app.core.deps import (
    CacheDep,
    CurrentAdminUser,
    CurrentUser,
    PaginationDep,
    SessionDep,
)
from app.core.security import create_access_token
from app.models.user import User
from app.services.user_service import UserService

router = APIRouter()


@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(
    current_user: CurrentUser,
) -> User:
    """
    Get current user profile.

    Returns the profile information of the authenticated user.
    """
    return current_user


@router.patch("/me", response_model=UserProfile)
async def update_current_user(
    data: UserUpdate,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> User:
    """
    Update current user profile.

    Updates the profile information of the authenticated user.
    """
    user_service = UserService(session, cache)

    update_data = data.model_dump(exclude_unset=True)
    updated_user = await user_service.update(current_user, update_data)

    return updated_user


@router.get("/me/preferences", response_model=UserPreferenceResponse)
async def get_user_preferences(
    current_user: CurrentUser,
    session: SessionDep,
) -> UserPreferenceResponse:
    """
    Get current user preferences.

    Returns the preferences of the authenticated user.
    """
    from app.models.user import UserPreference
    from sqlalchemy import select

    result = await session.execute(
        select(UserPreference).where(UserPreference.user_id == current_user.id)
    )
    preferences = result.scalar_one_or_none()

    if not preferences:
        # Create default preferences
        preferences = UserPreference(user_id=current_user.id)
        session.add(preferences)
        await session.commit()
        await session.refresh(preferences)

    return preferences


@router.patch("/me/preferences", response_model=UserPreferenceResponse)
async def update_user_preferences(
    data: UserPreferenceUpdate,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> UserPreferenceResponse:
    """
    Update current user preferences.

    Updates the preferences of the authenticated user.
    """
    user_service = UserService(session, cache)

    preferences = await user_service.update_preferences(current_user.id, data)

    return preferences


@router.delete("/me")
async def delete_current_user(
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Delete current user account.

    Deactivates the authenticated user account.
    """
    user_service = UserService(session, cache)
    await user_service.delete(current_user)

    return MessageResponse(message="Account deleted successfully")


# Admin endpoints
@router.get("", response_model=PaginatedResponse[UserProfile])
async def list_users(
    current_admin: CurrentAdminUser,
    session: SessionDep,
    pagination: PaginationDep,
) -> dict[str, any]:
    """
    List all users (Admin only).

    Returns a paginated list of all users.
    """
    from sqlalchemy import select

    offset, limit = pagination

    # Get total count
    from app.models.user import User
    from sqlalchemy import func

    count_result = await session.execute(select(func.count()).select_from(User))
    total = count_result.scalar()

    # Get users
    result = await session.execute(
        select(User)
        .order_by(User.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    users = result.scalars().all()

    total_pages = (total + limit - 1) // limit
    page = offset // limit + 1

    return {
        "items": users,
        "total": total,
        "page": page,
        "page_size": limit,
        "total_pages": total_pages,
    }


@router.get("/{user_id}", response_model=UserProfile)
async def get_user(
    user_id: uuid.UUID,
    current_admin: CurrentAdminUser,
    session: SessionDep,
) -> User:
    """
    Get user by ID (Admin only).

    Returns the profile of a specific user.
    """
    from sqlalchemy import select

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user


@router.delete("/{user_id}")
async def delete_user(
    user_id: uuid.UUID,
    current_admin: CurrentAdminUser,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Delete user by ID (Admin only).

    Deactivates a specific user account.
    """
    from sqlalchemy import select

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user_service = UserService(session, cache)
    await user_service.delete(user)

    return MessageResponse(message="User deleted successfully")
