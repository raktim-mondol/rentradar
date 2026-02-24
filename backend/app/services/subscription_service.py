"""
Subscription service for subscription-related business logic.
"""
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.subscription import (
    BillingEventResponse,
    SubscriptionResponse,
)
from app.core.redis import RedisCache, subscription_cache_key
from app.models.subscription import (
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
    SubscriptionTier,
)
from app.models.billing_event import BillingEvent, BillingEventType


class SubscriptionService:
    """Service for subscription-related operations."""

    def __init__(self, session: AsyncSession, cache: RedisCache):
        self.session = session
        self.cache = cache

    async def get_by_id(self, subscription_id: str | uuid.UUID) -> Optional[Subscription]:
        """
        Get subscription by ID.

        Args:
            subscription_id: Subscription ID

        Returns:
            Subscription or None
        """
        result = await self.session.execute(
            select(Subscription).where(Subscription.id == subscription_id)
        )
        return result.scalar_one_or_none()

    async def get_active_subscription(
        self,
        user_id: str | uuid.UUID,
    ) -> Optional[Subscription]:
        """
        Get active subscription for a user.

        Args:
            user_id: User ID

        Returns:
            Active subscription or None
        """
        result = await self.session.execute(
            select(Subscription)
            .where(Subscription.user_id == user_id)
            .where(
                Subscription.status.in_(
                    [SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING]
                )
            )
            .order_by(Subscription.created_at.desc())
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        user_id: str | uuid.UUID,
        plan_id: str | uuid.UUID,
        stripe_customer_id: str,
    ) -> Subscription:
        """
        Create a new subscription.

        Args:
            user_id: User ID
            plan_id: Plan ID
            stripe_customer_id: Stripe customer ID

        Returns:
            Created subscription
        """
        subscription = Subscription(
            user_id=user_id,
            plan_id=plan_id,
            stripe_customer_id=stripe_customer_id,
            status=SubscriptionStatus.INCOMPLETE,
        )

        self.session.add(subscription)
        await self.session.commit()
        await self.session.refresh(subscription)

        return subscription

    async def update_stripe_info(
        self,
        subscription: Subscription,
        stripe_subscription_id: str,
        stripe_subscription_item_id: str,
        status: SubscriptionStatus,
        current_period_start: Optional[datetime] = None,
        current_period_end: Optional[datetime] = None,
        trial_start: Optional[datetime] = None,
        trial_end: Optional[datetime] = None,
    ) -> Subscription:
        """
        Update subscription with Stripe webhook data.

        Args:
            subscription: Subscription to update
            stripe_subscription_id: Stripe subscription ID
            stripe_subscription_item_id: Stripe subscription item ID
            status: Subscription status
            current_period_start: Period start
            current_period_end: Period end
            trial_start: Trial start
            trial_end: Trial end

        Returns:
            Updated subscription
        """
        subscription.stripe_subscription_id = stripe_subscription_id
        subscription.stripe_subscription_item_id = stripe_subscription_item_id
        subscription.status = status
        subscription.current_period_start = current_period_start
        subscription.current_period_end = current_period_end
        subscription.trial_start = trial_start
        subscription.trial_end = trial_end

        await self.session.commit()
        await self.session.refresh(subscription)

        # Invalidate cache
        await self.cache.delete(subscription_cache_key(str(subscription.user_id)))

        return subscription

    async def cancel(
        self,
        subscription: Subscription,
        at_period_end: bool = False,
    ) -> Subscription:
        """
        Cancel a subscription.

        Args:
            subscription: Subscription to cancel
            at_period_end: Whether to cancel at period end

        Returns:
            Updated subscription
        """
        subscription.cancel_at_period_end = at_period_end

        if not at_period_end:
            subscription.status = SubscriptionStatus.CANCELED
            from datetime import datetime, timezone

            subscription.canceled_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(subscription)

        # Invalidate cache
        await self.cache.delete(subscription_cache_key(str(subscription.user_id)))

        return subscription

    async def get_plan_by_tier(
        self,
        tier: SubscriptionTier,
    ) -> Optional[SubscriptionPlan]:
        """
        Get subscription plan by tier.

        Args:
            tier: Subscription tier

        Returns:
            Plan or None
        """
        result = await self.session.execute(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.tier == tier)
            .where(SubscriptionPlan.is_active == True)
            .order_by(SubscriptionPlan.display_order.asc())
        )
        return result.scalar_one_or_none()

    async def list_plans(self) -> list[SubscriptionPlan]:
        """
        List all active subscription plans.

        Returns:
            List of plans
        """
        result = await self.session.execute(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.is_active == True)
            .order_by(SubscriptionPlan.display_order.asc())
        )
        return list(result.scalars().all())

    async def create_billing_event(
        self,
        event_type: BillingEventType,
        subscription_id: Optional[str | uuid.UUID],
        stripe_event_id: Optional[str] = None,
        amount: Optional[int] = None,
        currency: Optional[str] = None,
        description: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> BillingEvent:
        """
        Create a billing event.

        Args:
            event_type: Event type
            subscription_id: Subscription ID
            stripe_event_id: Stripe event ID
            amount: Amount in cents
            currency: Currency code
            description: Description
            metadata: Additional metadata

        Returns:
            Created billing event
        """
        event = BillingEvent(
            subscription_id=subscription_id,
            event_type=event_type,
            stripe_event_id=stripe_event_id,
            amount=amount,
            currency=currency,
            description=description,
            metadata=metadata,
        )

        self.session.add(event)
        await self.session.commit()
        await self.session.refresh(event)

        return event

    async def list_billing_events(
        self,
        subscription_id: str | uuid.UUID,
        offset: int = 0,
        limit: int = 20,
    ) -> list[BillingEvent]:
        """
        List billing events for a subscription.

        Args:
            subscription_id: Subscription ID
            offset: Query offset
            limit: Query limit

        Returns:
            List of billing events
        """
        result = await self.session.execute(
            select(BillingEvent)
            .where(BillingEvent.subscription_id == subscription_id)
            .order_by(BillingEvent.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def check_user_limits(self, user_id: str | uuid.UUID) -> dict:
        """
        Check user's subscription limits and usage.

        Args:
            user_id: User ID

        Returns:
            Dictionary with limits and current usage
        """
        subscription = await self.get_active_subscription(user_id)

        if not subscription:
            # Free tier defaults
            return {
                "tier": "free",
                "max_alerts": 5,
                "max_properties_tracked": 10,
                "max_api_requests_per_day": 100,
                "current_alerts": 0,
                "current_properties_tracked": 0,
                "can_create_alert": True,
                "can_track_property": True,
            }

        plan = await self.get_plan_by_tier(
            SubscriptionTier(subscription.plan.tier)
        )

        # Count current usage
        from app.models.alert import Alert
        from app.models.property import Property

        alerts_result = await self.session.execute(
            select(Alert)
            .where(Alert.user_id == user_id)
            .where(Alert.status == "active")
        )
        current_alerts = len(alerts_result.scalars().all())

        properties_result = await self.session.execute(
            select(Property)
            .where(Property.user_id == user_id)
            .where(Property.is_tracked == True)
        )
        current_properties = len(properties_result.scalars().all())

        return {
            "tier": plan.tier.value,
            "max_alerts": plan.max_alerts,
            "max_properties_tracked": plan.max_properties_tracked,
            "max_api_requests_per_day": plan.max_api_requests_per_day,
            "current_alerts": current_alerts,
            "current_properties_tracked": current_properties,
            "can_create_alert": current_alerts < plan.max_alerts,
            "can_track_property": current_properties < plan.max_properties_tracked,
        }
