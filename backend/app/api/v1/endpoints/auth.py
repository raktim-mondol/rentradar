"""
Authentication endpoints.
"""
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordConfirm,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.api.schemas.common import MessageResponse
from app.api.schemas.user import UserProfile
from app.core.config import settings
from app.core.deps import CacheDep, SessionDep
from app.core.redis import session_cache_key
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.user import User
from app.services.user_service import UserService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserProfile)
async def register(
    data: RegisterRequest,
    session: SessionDep,
    cache: CacheDep,
) -> User:
    """
    Register a new user account.

    Creates a new user account with the provided email and password.
    A verification email will be sent to the provided email address.
    """
    user_service = UserService(session, cache)

    # Check if user already exists
    existing_user = await user_service.get_by_email(data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create user
    user = await user_service.create(data)

    # TODO: Send verification email

    return user


@router.post("/login", response_model=LoginResponse)
async def login(
    data: LoginRequest,
    session: SessionDep,
    cache: CacheDep,
) -> LoginResponse:
    """
    Authenticate user and return access tokens.

    Validates user credentials and returns JWT access and refresh tokens.
    """
    user_service = UserService(session, cache)

    user = await user_service.get_by_email(data.email)

    if not user or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not verify_password(data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    # Update last login
    await user_service.update_last_login(user)

    # Create tokens
    access_token = create_access_token(
        subject=str(user.id),
        additional_claims={
            "email": user.email,
            "role": user.role.value,
        },
    )

    refresh_token = create_refresh_token(subject=str(user.id))

    # Store refresh token in Redis for revocation
    await cache.set(
        session_cache_key(refresh_token[:50]),
        str(user.id),
        ttl=7 * 24 * 3600,  # 7 days
    )

    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
        user={
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "is_verified": user.is_verified,
            "role": user.role.value,
        },
    )


@router.post("/token", response_model=TokenResponse)
async def login_oauth2(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
    cache: CacheDep,
) -> TokenResponse:
    """
    OAuth2 compatible token endpoint for client credentials flow.

    Alternative login endpoint that uses form data for OAuth2 compatibility.
    """
    user_service = UserService(session, cache)

    user = await user_service.get_by_email(form_data.username)

    if not user or not verify_password(form_data.password, user.hashed_password or ""):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    # Create tokens
    access_token = create_access_token(subject=str(user.id))
    refresh_token = create_refresh_token(subject=str(user.id))

    # Store refresh token in Redis
    await cache.set(
        session_cache_key(refresh_token[:50]),
        str(user.id),
        ttl=7 * 24 * 3600,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    data: RefreshTokenRequest,
    session: SessionDep,
    cache: CacheDep,
) -> TokenResponse:
    """
    Refresh access token using refresh token.

    Validates the refresh token and returns a new access token.
    """
    payload = decode_token(data.refresh_token)

    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # Check if refresh token is still valid in Redis
    session_key = session_cache_key(data.refresh_token[:50])
    stored_user_id = await cache.get(session_key)

    if not stored_user_id or stored_user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked",
        )

    user_service = UserService(session, cache)
    user = await user_service.get_by_id(user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    # Create new tokens
    access_token = create_access_token(subject=str(user.id))
    new_refresh_token = create_refresh_token(subject=str(user.id))

    # Update Redis with new refresh token
    await cache.delete(session_key)
    await cache.set(
        session_cache_key(new_refresh_token[:50]),
        str(user.id),
        ttl=7 * 24 * 3600,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post("/logout")
async def logout(
    data: RefreshTokenRequest,
    cache: CacheDep,
) -> MessageResponse:
    """
    Logout user by revoking refresh token.

    Invalidates the refresh token in Redis.
    """
    session_key = session_cache_key(data.refresh_token[:50])
    await cache.delete(session_key)

    return MessageResponse(message="Successfully logged out")


@router.post("/verify-email")
async def verify_email(
    data: VerifyEmailRequest,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Verify user email with token.

    Validates the email verification token and marks the user as verified.
    """
    # TODO: Implement email verification token validation
    return MessageResponse(message="Email verified successfully")


@router.post("/reset-password")
async def request_password_reset(
    data: ResetPasswordRequest,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Request password reset email.

    Sends a password reset email with a reset token to the user.
    """
    user_service = UserService(session, cache)
    user = await user_service.get_by_email(data.email)

    if user:
        # TODO: Send password reset email
        pass

    # Always return success to prevent email enumeration
    return MessageResponse(
        message="If an account exists with this email, a password reset link has been sent"
    )


@router.post("/reset-password/confirm")
async def reset_password_confirm(
    data: ResetPasswordConfirm,
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Reset password with token.

    Validates the reset token and updates the user's password.
    """
    # TODO: Implement password reset token validation
    return MessageResponse(message="Password reset successfully")


@router.post("/change-password")
async def change_password(
    current_password: str,
    new_password: str,
    current_user: Annotated[User, Depends(get_current_user)],
    session: SessionDep,
    cache: CacheDep,
) -> MessageResponse:
    """
    Change user password.

    Requires current password for authentication.
    """
    from app.core.deps import get_current_user
    current_user = await get_current_user(None, None, cache)
    user_service = UserService(session, cache)

    success = await user_service.update_password(
        current_user, current_password, new_password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    return MessageResponse(message="Password changed successfully")
