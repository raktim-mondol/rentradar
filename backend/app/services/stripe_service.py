"""
Stripe service for payment processing.
"""
import logging
from typing import Any, Optional

import stripe

from app.core.config import settings

logger = logging.getLogger(__name__)


class StripeService:
    """Service for Stripe payment operations."""

    def __init__(self):
        stripe.api_key = settings.stripe_secret_key

    async def create_customer(
        self,
        email: str,
        name: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> stripe.Customer:
        """
        Create a Stripe customer.

        Args:
            email: Customer email
            name: Customer name
            metadata: Optional metadata

        Returns:
            Stripe customer object
        """
        customer_params: dict[str, Any] = {
            "email": email,
        }

        if name:
            customer_params["name"] = name

        if metadata:
            customer_params["metadata"] = metadata

        try:
            customer = stripe.Customer.create(**customer_params)
            return customer
        except stripe.StripeError as e:
            logger.error(f"Stripe customer creation error: {e}")
            raise

    async def get_or_create_customer(
        self,
        email: str,
        name: Optional[str] = None,
        existing_customer_id: Optional[str] = None,
    ) -> stripe.Customer:
        """
        Get existing customer or create a new one.

        Args:
            email: Customer email
            name: Customer name
            existing_customer_id: Existing Stripe customer ID

        Returns:
            Stripe customer object
        """
        if existing_customer_id:
            try:
                customer = stripe.Customer.retrieve(existing_customer_id)
                return customer
            except stripe.StripeError:
                pass

        return await self.create_customer(email, name)

    async def create_checkout_session(
        self,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[dict] = None,
        trial_period_days: Optional[int] = None,
    ) -> stripe.checkout.Session:
        """
        Create a Stripe checkout session.

        Args:
            customer_id: Stripe customer ID
            price_id: Stripe price ID
            success_url: URL to redirect to on success
            cancel_url: URL to redirect to on cancel
            metadata: Optional metadata
            trial_period_days: Optional trial period in days

        Returns:
            Stripe checkout session
        """
        session_params: dict[str, Any] = {
            "customer": customer_id,
            "payment_method_types": ["card"],
            "line_items": [
                {
                    "price": price_id,
                    "quantity": 1,
                }
            ],
            "mode": "subscription",
            "success_url": success_url,
            "cancel_url": cancel_url,
        }

        if metadata:
            session_params["metadata"] = metadata

        if trial_period_days:
            session_params["subscription_data"] = {
                "trial_period_days": trial_period_days,
            }

        try:
            session = stripe.checkout.Session.create(**session_params)
            return session
        except stripe.StripeError as e:
            logger.error(f"Stripe checkout session creation error: {e}")
            raise

    async def create_billing_portal_session(
        self,
        customer_id: str,
        return_url: str,
    ) -> stripe.billingportal.Session:
        """
        Create a Stripe billing portal session.

        Args:
            customer_id: Stripe customer ID
            return_url: URL to redirect to after portal session

        Returns:
            Stripe billing portal session
        """
        try:
            session = stripe.billingportal.Session.create(
                customer=customer_id,
                return_url=return_url,
            )
            return session
        except stripe.StripeError as e:
            logger.error(f"Stripe billing portal session error: {e}")
            raise

    async def cancel_subscription(
        self,
        subscription_id: str,
        at_period_end: bool = True,
    ) -> stripe.Subscription:
        """
        Cancel a Stripe subscription.

        Args:
            subscription_id: Stripe subscription ID
            at_period_end: Whether to cancel at period end

        Returns:
            Updated subscription
        """
        try:
            if at_period_end:
                subscription = stripe.Subscription.modify(
                    subscription_id,
                    cancel_at_period_end=True,
                )
            else:
                subscription = stripe.Subscription.delete(subscription_id)

            return subscription
        except stripe.StripeError as e:
            logger.error(f"Stripe subscription cancellation error: {e}")
            raise

    async def construct_webhook_event(
        self,
        payload: bytes,
        sig_header: str,
    ) -> stripe.Event:
        """
        Construct a webhook event from payload.

        Args:
            payload: Raw request payload
            sig_header: Stripe signature header

        Returns:
            Stripe event object

        Raises:
            ValueError: If signature is invalid
        """
        try:
            event = stripe.Webhook.construct_event(
                payload,
                sig_header,
                settings.stripe_webhook_secret,
            )
            return event
        except ValueError as e:
            logger.error(f"Stripe webhook signature verification failed: {e}")
            raise
        except stripe.StripeError as e:
            logger.error(f"Stripe webhook construction error: {e}")
            raise

    async def get_subscription(self, subscription_id: str) -> stripe.Subscription:
        """
        Get a Stripe subscription.

        Args:
            subscription_id: Stripe subscription ID

        Returns:
            Stripe subscription object
        """
        try:
            return stripe.Subscription.retrieve(subscription_id)
        except stripe.StripeError as e:
            logger.error(f"Stripe subscription retrieval error: {e}")
            raise

    async def get_price(self, price_id: str) -> stripe.Price:
        """
        Get a Stripe price.

        Args:
            price_id: Stripe price ID

        Returns:
            Stripe price object
        """
        try:
            return stripe.Price.retrieve(price_id)
        except stripe.StripeError as e:
            logger.error(f"Stripe price retrieval error: {e}")
            raise

    async def list_prices(
        self,
        lookup_keys: Optional[list[str]] = None,
        active: bool = True,
    ) -> list[stripe.Price]:
        """
        List Stripe prices.

        Args:
            lookup_keys: Optional list of lookup keys to filter
            active: Whether to return only active prices

        Returns:
            List of Stripe price objects
        """
        try:
            params: dict[str, Any] = {"active": active}

            if lookup_keys:
                params["lookup_keys"] = lookup_keys

            prices = stripe.Price.list(**params)
            return prices.data
        except stripe.StripeError as e:
            logger.error(f"Stripe price list error: {e}")
            raise
