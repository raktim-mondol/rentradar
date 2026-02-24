"""
Subscription related schemas.
"""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.subscription import SubscriptionStatus, SubscriptionTier


class SubscriptionBase(BaseModel):
    """Base subscription schema."""

    tier: SubscriptionTier
    status: SubscriptionStatus


class SubscriptionCreateRequest(BaseModel):
    """Subscription creation request."""

    tier: SubscriptionTier
    payment_method_id: str


class SubscriptionUpdateRequest(BaseModel):
    """Subscription update request."""

    tier: Optional[SubscriptionTier] = None
    cancel_at_period_end: Optional[bool] = None


class SubscriptionResponse(SubscriptionBase):
    """Subscription response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    plan_id: uuid.UUID
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    trial_start: Optional[datetime] = None
    trial_end: Optional[datetime] = None
    cancel_at_period_end: bool
    canceled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    # Include plan details
    plan_name: Optional[str] = None
    plan_price: Optional[int] = None


class BillingEventResponse(BaseModel):
    """Billing event response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subscription_id: Optional[uuid.UUID] = None
    event_type: str
    stripe_event_id: Optional[str] = None
    stripe_invoice_id: Optional[str] = None
    stripe_payment_intent_id: Optional[str] = None
    amount: Optional[int] = None
    currency: Optional[str] = None
    description: Optional[str] = None
    metadata: Optional[dict] = None
    processed: bool
    error_message: Optional[str] = None
    created_at: datetime
    processed_at: Optional[datetime] = None


class CheckoutSessionResponse(BaseModel):
    """Stripe checkout session response."""

    checkout_url: str
    session_id: str
