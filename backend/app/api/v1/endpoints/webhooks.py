"""
Webhook endpoints for external services.
"""
import logging
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.common import MessageResponse
from app.core.config import settings
from app.core.deps import SessionDep
from app.core.redis import get_cache
from app.models.billing_event import BillingEvent, BillingEventType
from app.models.subscription import Subscription, SubscriptionStatus
from app.services.stripe_service import StripeService
from app.services.subscription_service import SubscriptionService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/stripe", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    session: SessionDep,
    cache = Depends(get_cache),
    stripe_signature: str = Header(..., alias="Stripe-Signature"),
) -> MessageResponse:
    """
    Handle Stripe webhook events.

    Processes incoming webhook events from Stripe including:
    - checkout.session.completed
    - customer.subscription.created
    - customer.subscription.updated
    - customer.subscription.deleted
    - invoice.paid
    - invoice.payment_failed
    """
    payload = await request.body()

    # Verify webhook signature
    stripe_service = StripeService()
    sub_service = SubscriptionService(session, cache)

    try:
        event = await stripe_service.construct_webhook_event(payload, stripe_signature)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid signature: {e}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Webhook error: {e}",
        )

    logger.info(f"Received Stripe webhook: {event.type}")

    # Handle different event types
    event_handlers = {
        "checkout.session.completed": _handle_checkout_completed,
        "customer.subscription.created": _handle_subscription_created,
        "customer.subscription.updated": _handle_subscription_updated,
        "customer.subscription.deleted": _handle_subscription_deleted,
        "invoice.paid": _handle_invoice_paid,
        "invoice.payment_failed": _handle_payment_failed,
        "invoice.upcoming": _handle_invoice_upcoming,
    }

    handler = event_handlers.get(event.type)
    if handler:
        try:
            await handler(event, session, sub_service)
        except Exception as e:
            logger.error(f"Error handling webhook event {event.type}: {e}")
            # Don't raise - we want to acknowledge receipt
    else:
        logger.warning(f"Unhandled Stripe event type: {event.type}")

    return MessageResponse(message="Webhook received")


async def _handle_checkout_completed(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle checkout.session.completed event."""
    session_data = event.data.object
    customer_id = session_data.customer
    metadata = session_data.metadata

    user_id = metadata.get("user_id") if metadata else None
    tier = metadata.get("tier") if metadata else None

    if not user_id or not tier:
        logger.warning("Checkout session missing user_id or tier in metadata")
        return

    # Create billing event
    await sub_service.create_billing_event(
        event_type=BillingEventType.CHARGE_SUCCESS,
        subscription_id=None,  # Will be linked when subscription is created
        stripe_event_id=event.id,
        amount=session_data.amount_total,
        currency=session_data.currency,
        description=f"Checkout completed: {tier}",
        metadata={"metadata": metadata},
    )


async def _handle_subscription_created(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle customer.subscription.created event."""
    sub_data = event.data.object

    # Find subscription by Stripe customer ID
    from sqlalchemy import select

    result = await session.execute(
        select(Subscription).where(
            Subscription.stripe_customer_id == sub_data.customer
        )
    )
    subscription = result.scalar_one_or_none()

    if not subscription:
        logger.warning(f"No subscription found for customer {sub_data.customer}")
        return

    # Update subscription with Stripe data
    await sub_service.update_stripe_info(
        subscription=subscription,
        stripe_subscription_id=sub_data.id,
        stripe_subscription_item_id=sub_data.items.data[0].id if sub_data.items.data else None,
        status=_map_stripe_status(sub_data.status),
        current_period_start=datetime.fromtimestamp(sub_data.current_period_start, tz=timezone.utc),
        current_period_end=datetime.fromtimestamp(sub_data.current_period_end, tz=timezone.utc),
        trial_start=datetime.fromtimestamp(sub_data.trial_start) if sub_data.trial_start else None,
        trial_end=datetime.fromtimestamp(sub_data.trial_end) if sub_data.trial_end else None,
    )

    # Create billing event
    await sub_service.create_billing_event(
        event_type=BillingEventType.SUBSCRIPTION_CREATED,
        subscription_id=subscription.id,
        stripe_event_id=event.id,
        description="Subscription created in Stripe",
    )


async def _handle_subscription_updated(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle customer.subscription.updated event."""
    sub_data = event.data.object

    from sqlalchemy import select

    result = await session.execute(
        select(Subscription).where(
            Subscription.stripe_subscription_id == sub_data.id
        )
    )
    subscription = result.scalar_one_or_none()

    if not subscription:
        logger.warning(f"No subscription found for Stripe subscription {sub_data.id}")
        return

    # Update subscription
    await sub_service.update_stripe_info(
        subscription=subscription,
        stripe_subscription_id=sub_data.id,
        stripe_subscription_item_id=sub_data.items.data[0].id if sub_data.items.data else None,
        status=_map_stripe_status(sub_data.status),
        current_period_start=datetime.fromtimestamp(sub_data.current_period_start, tz=timezone.utc),
        current_period_end=datetime.fromtimestamp(sub_data.current_period_end, tz=timezone.utc),
        trial_start=datetime.fromtimestamp(sub_data.trial_start) if sub_data.trial_start else None,
        trial_end=datetime.fromtimestamp(sub_data.trial_end) if sub_data.trial_end else None,
    )

    # Check if cancellation was scheduled
    if sub_data.cancel_at_period_end and not subscription.cancel_at_period_end:
        await sub_service.create_billing_event(
            event_type=BillingEventType.SUBSCRIPTION_CANCELED,
            subscription_id=subscription.id,
            stripe_event_id=event.id,
            description="Subscription scheduled for cancellation at period end",
        )


async def _handle_subscription_deleted(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle customer.subscription.deleted event."""
    sub_data = event.data.object

    from sqlalchemy import select

    result = await session.execute(
        select(Subscription).where(
            Subscription.stripe_subscription_id == sub_data.id
        )
    )
    subscription = result.scalar_one_or_none()

    if subscription:
        await sub_service.cancel(subscription, at_period_end=False)

        await sub_service.create_billing_event(
            event_type=BillingEventType.SUBSCRIPTION_CANCELED,
            subscription_id=subscription.id,
            stripe_event_id=event.id,
            description="Subscription canceled immediately",
        )


async def _handle_invoice_paid(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle invoice.paid event."""
    invoice_data = event.data.object

    from sqlalchemy import select

    result = await session.execute(
        select(Subscription).where(
            Subscription.stripe_subscription_id == invoice_data.subscription
        )
    )
    subscription = result.scalar_one_or_none()

    if subscription:
        await sub_service.create_billing_event(
            event_type=BillingEventType.INVOICE_PAID,
            subscription_id=subscription.id,
            stripe_event_id=event.id,
            stripe_invoice_id=invoice_data.id,
            stripe_payment_intent_id=invoice_data.payment_intent,
            amount=invoice_data.amount_paid,
            currency=invoice_data.currency,
            description=f"Invoice paid: {invoice_data.number}",
            metadata={"invoice_number": invoice_data.number},
        )


async def _handle_payment_failed(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle invoice.payment_failed event."""
    invoice_data = event.data.object

    from sqlalchemy import select

    result = await session.execute(
        select(Subscription).where(
            Subscription.stripe_subscription_id == invoice_data.subscription
        )
    )
    subscription = result.scalar_one_or_none()

    if subscription:
        # Update subscription status
        subscription.status = SubscriptionStatus.PAST_DUE
        await session.commit()

        await sub_service.create_billing_event(
            event_type=BillingEventType.INVOICE_FAILED,
            subscription_id=subscription.id,
            stripe_event_id=event.id,
            stripe_invoice_id=invoice_data.id,
            amount=invoice_data.amount_due,
            currency=invoice_data.currency,
            description="Invoice payment failed",
        )


async def _handle_invoice_upcoming(
    event: stripe.Event,
    session: AsyncSession,
    sub_service: SubscriptionService,
) -> None:
    """Handle invoice.upcoming event (sent 3-7 days before renewal)."""
    invoice_data = event.data.object

    from sqlalchemy import select

    result = await session.execute(
        select(Subscription).where(
            Subscription.stripe_subscription_id == invoice_data.subscription
        )
    )
    subscription = result.scalar_one_or_none()

    if subscription:
        await sub_service.create_billing_event(
            event_type=BillingEventType.INVOICE_CREATED,
            subscription_id=subscription.id,
            stripe_event_id=event.id,
            amount=invoice_data.amount_due,
            currency=invoice_data.currency,
            description=f"Invoice upcoming: {invoice_data.amount_due / 100} {invoice_data.currency.upper()}",
        )


def _map_stripe_status(stripe_status: str) -> SubscriptionStatus:
    """Map Stripe subscription status to internal status."""
    mapping = {
        "active": SubscriptionStatus.ACTIVE,
        "past_due": SubscriptionStatus.PAST_DUE,
        "canceled": SubscriptionStatus.CANCELED,
        "unpaid": SubscriptionStatus.CANCELED,
        "incomplete": SubscriptionStatus.INCOMPLETE,
        "incomplete_expired": SubscriptionStatus.INCOMPLETE_EXPIRED,
        "trialing": SubscriptionStatus.TRIALING,
        "paused": SubscriptionStatus.PAUSED,
    }
    return mapping.get(stripe_status, SubscriptionStatus.INCOMPLETE)
