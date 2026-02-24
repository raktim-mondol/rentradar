"""
Subscription management endpoints.
"""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.common import MessageResponse, PaginatedResponse
from app.api.schemas.subscription import (
    BillingEventResponse,
    CheckoutSessionResponse,
    SubscriptionResponse,
)
from app.core.config import settings
from app.core.deps import CacheDep, CurrentUser, PaginationDep, SessionDep
from app.models.subscription import SubscriptionTier
from app.services.stripe_service import StripeService
from app.services.subscription_service import SubscriptionService

router = APIRouter()


@router.get("", response_model=list[SubscriptionResponse])
async def list_subscription_plans(
    session: SessionDep,
    cache: CacheDep,
) -> list:
    """
    List available subscription plans.

    Returns all active subscription plans with pricing and features.
    """
    sub_service = SubscriptionService(session, cache)
    plans = await sub_service.list_plans()

    return [
        {
            "id": plan.id,
            "name": plan.name,
            "tier": plan.tier.value,
            "price_monthly": plan.price_monthly,
            "price_yearly": plan.price_yearly,
            "features": plan.features,
            "max_alerts": plan.max_alerts,
            "max_properties_tracked": plan.max_properties_tracked,
            "max_api_requests_per_day": plan.max_api_requests_per_day,
            "display_order": plan.display_order,
        }
        for plan in plans
    ]


@router.get("/current", response_model=SubscriptionResponse)
async def get_current_subscription(
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> dict:
    """
    Get current user's subscription.

    Returns the active subscription details for the authenticated user.
    """
    sub_service = SubscriptionService(session, cache)
    subscription = await sub_service.get_active_subscription(current_user.id)

    if not subscription:
        # Return free tier info
        plan = await sub_service.get_plan_by_tier(SubscriptionTier.FREE)
        return {
            "id": None,
            "user_id": str(current_user.id),
            "tier": SubscriptionTier.FREE,
            "status": "active",
            "plan_name": "Free",
            "plan_price": 0,
            "current_period_start": None,
            "current_period_end": None,
            "trial_start": None,
            "trial_end": None,
            "cancel_at_period_end": False,
            "canceled_at": None,
            "created_at": current_user.created_at,
            "updated_at": current_user.updated_at,
        }

    plan = await sub_service.get_plan_by_tier(
        SubscriptionTier(subscription.plan.tier)
    )

    return {
        "id": str(subscription.id),
        "user_id": str(subscription.user_id),
        "tier": subscription.status,
        "status": subscription.status.value,
        "plan_id": str(subscription.plan_id),
        "stripe_customer_id": subscription.stripe_customer_id,
        "stripe_subscription_id": subscription.stripe_subscription_id,
        "current_period_start": subscription.current_period_start,
        "current_period_end": subscription.current_period_end,
        "trial_start": subscription.trial_start,
        "trial_end": subscription.trial_end,
        "cancel_at_period_end": subscription.cancel_at_period_end,
        "canceled_at": subscription.canceled_at,
        "created_at": subscription.created_at,
        "updated_at": subscription.updated_at,
        "plan_name": plan.name if plan else None,
        "plan_price": plan.price_monthly if plan else None,
    }


@router.get("/limits")
async def get_subscription_limits(
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> dict:
    """
    Get current user's subscription limits and usage.

    Returns the limits and current usage for the authenticated user.
    """
    sub_service = SubscriptionService(session, cache)
    limits = await sub_service.check_user_limits(current_user.id)

    return limits


@router.post("/checkout", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    tier: SubscriptionTier,
    success_url: str | None = None,
    cancel_url: str | None = None,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> dict:
    """
    Create Stripe checkout session.

    Initiates a new subscription checkout session with Stripe.
    """
    sub_service = SubscriptionService(session, cache)
    stripe_service = StripeService()

    # Get plan
    plan = await sub_service.get_plan_by_tier(tier)

    if not plan:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No plan found for tier: {tier.value}",
        )

    # Get or create Stripe customer
    customer = await stripe_service.get_or_create_customer(
        email=current_user.email,
        name=current_user.full_name,
        existing_customer_id=None,
    )

    # Create checkout session
    success_url = success_url or f"{settings.cors_origins_list[0]}/checkout/success"
    cancel_url = cancel_url or f"{settings.cors_origins_list[0]}/checkout/cancel"

    checkout_session = await stripe_service.create_checkout_session(
        customer_id=customer.id,
        price_id=plan.stripe_price_id,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={"user_id": str(current_user.id), "tier": tier.value},
    )

    # Create subscription record
    await sub_service.create(
        user_id=current_user.id,
        plan_id=plan.id,
        stripe_customer_id=customer.id,
    )

    return {
        "checkout_url": checkout_session.url,
        "session_id": checkout_session.id,
    }


@router.post("/portal")
async def create_billing_portal_session(
    return_url: str | None = None,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> dict:
    """
    Create Stripe billing portal session.

    Provides access to the Stripe billing portal for managing subscriptions.
    """
    sub_service = SubscriptionService(session, cache)
    stripe_service = StripeService()

    subscription = await sub_service.get_active_subscription(current_user.id)

    if not subscription or not subscription.stripe_customer_id:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription found",
        )

    return_url = return_url or f"{settings.cors_origins_list[0]}/settings/subscription"

    portal_session = await stripe_service.create_billing_portal_session(
        customer_id=subscription.stripe_customer_id,
        return_url=return_url,
    )

    return {"portal_url": portal_session.url}


@router.post("/cancel")
async def cancel_subscription(
    at_period_end: bool = True,
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
) -> SubscriptionResponse:
    """
    Cancel current subscription.

    Cancels the active subscription for the authenticated user.
    """
    sub_service = SubscriptionService(session, cache)
    stripe_service = StripeService()

    subscription = await sub_service.get_active_subscription(current_user.id)

    if not subscription:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription found",
        )

    # Cancel in Stripe
    if subscription.stripe_subscription_id:
        await stripe_service.cancel_subscription(
            subscription.stripe_subscription_id,
            at_period_end=at_period_end,
        )

    # Update local record
    updated_subscription = await sub_service.cancel(
        subscription,
        at_period_end=at_period_end,
    )

    plan = await sub_service.get_plan_by_tier(
        SubscriptionTier(updated_subscription.plan.tier)
    )

    return {
        "id": str(updated_subscription.id),
        "user_id": str(updated_subscription.user_id),
        "tier": updated_subscription.status,
        "status": updated_subscription.status.value,
        "plan_id": str(updated_subscription.plan_id),
        "stripe_customer_id": updated_subscription.stripe_customer_id,
        "stripe_subscription_id": updated_subscription.stripe_subscription_id,
        "current_period_start": updated_subscription.current_period_start,
        "current_period_end": updated_subscription.current_period_end,
        "trial_start": updated_subscription.trial_start,
        "trial_end": updated_subscription.trial_end,
        "cancel_at_period_end": updated_subscription.cancel_at_period_end,
        "canceled_at": updated_subscription.canceled_at,
        "created_at": updated_subscription.created_at,
        "updated_at": updated_subscription.updated_at,
        "plan_name": plan.name if plan else None,
        "plan_price": plan.price_monthly if plan else None,
    }


@router.get("/billing-events", response_model=PaginatedResponse[BillingEventResponse])
async def list_billing_events(
    current_user: CurrentUser,
    session: SessionDep,
    cache: CacheDep,
    pagination: PaginationDep,
) -> dict:
    """
    List billing events for current subscription.

    Returns historical billing events for the user's subscription.
    """
    sub_service = SubscriptionService(session, cache)
    subscription = await sub_service.get_active_subscription(current_user.id)

    offset, limit = pagination

    if not subscription:
        return {
            "items": [],
            "total": 0,
            "page": offset // limit + 1,
            "page_size": limit,
            "total_pages": 0,
        }

    events = await sub_service.list_billing_events(
        subscription.id,
        offset=offset,
        limit=limit,
    )

    total = len(events)
    total_pages = (total + limit - 1) // limit
    page = offset // limit + 1

    return {
        "items": events,
        "total": total,
        "page": page,
        "page_size": limit,
        "total_pages": total_pages,
    }
