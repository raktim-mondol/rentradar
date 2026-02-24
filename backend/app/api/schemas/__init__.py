"""
API schemas for request and response validation.
"""
from app.api.schemas.alert import (
    AlertCreate,
    AlertResponse,
    AlertUpdate,
    AlertTriggerResponse,
)
from app.api.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordConfirm,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.api.schemas.common import (
    ErrorResponse,
    MessageResponse,
    PaginatedResponse,
)
from app.api.schemas.property import (
    PropertyCreate,
    PropertyImageResponse,
    PropertyResponse,
    PropertySearchQuery,
    PropertyUpdate,
)
from app.api.schemas.subscription import (
    BillingEventResponse,
    SubscriptionCreateRequest,
    SubscriptionResponse,
    SubscriptionUpdateRequest,
)
from app.api.schemas.user import (
    UserPreferenceResponse,
    UserPreferenceUpdate,
    UserProfile,
    UserUpdate,
)

__all__ = [
    "ErrorResponse",
    "MessageResponse",
    "PaginatedResponse",
    "UserProfile",
    "UserUpdate",
    "UserPreferenceResponse",
    "UserPreferenceUpdate",
    "PropertyResponse",
    "PropertyCreate",
    "PropertyUpdate",
    "PropertySearchQuery",
    "PropertyImageResponse",
    "AlertResponse",
    "AlertCreate",
    "AlertUpdate",
    "AlertTriggerResponse",
    "SubscriptionResponse",
    "SubscriptionCreateRequest",
    "SubscriptionUpdateRequest",
    "BillingEventResponse",
    "RegisterRequest",
    "LoginRequest",
    "LoginResponse",
    "RefreshTokenRequest",
    "VerifyEmailRequest",
    "ResetPasswordRequest",
    "ResetPasswordConfirm",
]
