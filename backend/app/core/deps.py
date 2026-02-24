"""
FastAPI dependencies for authentication and database access.
"""
from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.core.redis import get_cache
from app.core.security import decode_token
from app.models.user import User, UserRole
from app.services.user_service import UserService

# Security schemes
http_bearer = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# Type aliases for dependency injection
SessionDep = Annotated[AsyncSession, Depends(get_async_db)]
CacheDep = Annotated[object, Depends(get_cache)]


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(http_bearer)],
    cache: CacheDep,
) -> User:
    """
    Get the current authenticated user from JWT token.

    Args:
        session: Database session
        credentials: HTTP Bearer credentials
        cache: Redis cache

    Returns:
        Current user

    Raises:
        HTTPException: If authentication fails
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = decode_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id: str = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_service = UserService(session, cache)

    # Try to get from cache first
    user = await user_service.get_by_id_cached(user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    return user


async def get_current_user_optional(
    session: SessionDep,
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(http_bearer)],
    cache: CacheDep,
) -> Optional[User]:
    """
    Get the current user if authenticated, otherwise return None.

    Args:
        session: Database session
        credentials: HTTP Bearer credentials
        cache: Redis cache

    Returns:
        Current user or None
    """
    if credentials is None:
        return None

    try:
        return await get_current_user(session, credentials, cache)
    except HTTPException:
        return None


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """
    Get the current active user.

    Args:
        current_user: Current authenticated user

    Returns:
        Current active user

    Raises:
        HTTPException: If user is not active
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    return current_user


async def get_current_verified_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """
    Get the current verified user.

    Args:
        current_user: Current authenticated user

    Returns:
        Current verified user

    Raises:
        HTTPException: If user is not verified
    """
    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified",
        )
    return current_user


async def get_current_admin_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """
    Get the current admin user.

    Args:
        current_user: Current authenticated user

    Returns:
        Current admin user

    Raises:
        HTTPException: If user is not an admin
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions",
        )
    return current_user


async def require_subscription(
    current_user: Annotated[User, Depends(get_current_active_user)],
    session: SessionDep,
    cache: CacheDep,
) -> User:
    """
    Require user to have an active subscription.

    Args:
        current_user: Current authenticated user
        session: Database session
        cache: Redis cache

    Returns:
        Current user with active subscription

    Raises:
        HTTPException: If user has no active subscription
    """
    from app.services.subscription_service import SubscriptionService

    sub_service = SubscriptionService(session, cache)
    subscription = await sub_service.get_active_subscription(current_user.id)

    if subscription is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active subscription required",
        )

    return current_user


# Pagination parameters
def get_pagination(
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
) -> tuple[int, int]:
    """
    Get pagination parameters.

    Args:
        page: Page number (1-indexed)
        page_size: Number of items per page

    Returns:
        Tuple of (offset, limit)
    """
    offset = (page - 1) * page_size
    return offset, page_size


# Type aliases for commonly used dependencies
CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentUserOptional = Annotated[Optional[User], Depends(get_current_user_optional)]
CurrentAdminUser = Annotated[User, Depends(get_current_admin_user)]
CurrentVerifiedUser = Annotated[User, Depends(get_current_verified_user)]
PaginationDep = Annotated[tuple[int, int], Depends(get_pagination)]
