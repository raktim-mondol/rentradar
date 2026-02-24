-- Migration: Billing events table (Stripe webhook log)
-- Description: Log of Stripe webhook events for billing history and reconciliation
-- Dependencies: subscriptions (015_subscriptions.sql)

CREATE TABLE IF NOT EXISTS public.billing_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Stripe event details
    stripe_event_id TEXT UNIQUE NOT NULL,
    stripe_event_type TEXT NOT NULL,  -- e.g., 'invoice.payment_succeeded'
    stripe_event_timestamp TIMESTAMP WITH TIME ZONE NOT NULL,

    -- References
    user_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    subscription_id UUID REFERENCES public.subscriptions(id) ON DELETE SET NULL,
    stripe_customer_id TEXT,
    stripe_subscription_id TEXT,
    stripe_invoice_id TEXT,
    stripe_payment_intent_id TEXT,

    -- Event data (snapshot from Stripe)
    event_data JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- Processing status
    processing_status TEXT DEFAULT 'pending' CHECK (processing_status IN ('pending', 'processed', 'failed', 'ignored')),
    processed_at TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    last_retry_at TIMESTAMP WITH TIME ZONE,

    -- Event-specific data (extracted for easy querying)
    amount NUMERIC(10, 2),            -- Payment amount
    currency TEXT DEFAULT 'aud',
    invoice_number TEXT,
    receipt_url TEXT,
    description TEXT,

    -- Payment details
    payment_method_type TEXT,          -- 'card', 'bank_account', etc.
    payment_method_details JSONB,

    -- Invoice details
    invoice_period_start TIMESTAMP WITH TIME ZONE,
    invoice_period_end TIMESTAMP WITH TIME ZONE,
    invoice_subtotal NUMERIC(10, 2),
    invoice_tax NUMERIC(10, 2),
    invoice_total NUMERIC(10, 2),
    invoice_amount_due NUMERIC(10, 2),
    invoice_amount_paid NUMERIC(10, 2),
    invoice_amount_remaining NUMERIC(10, 2),

    -- Discount/refund details
    discount_amount NUMERIC(10, 2),
    refund_amount NUMERIC(10, 2),

    -- Metadata
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_billing_events_stripe_event_id ON public.billing_events(stripe_event_id);
CREATE INDEX idx_billing_events_user_id ON public.billing_events(user_id);
CREATE INDEX idx_billing_events_subscription_id ON public.billing_events(subscription_id);
CREATE INDEX idx_billing_events_stripe_customer_id ON public.billing_events(stripe_customer_id);
CREATE INDEX idx_billing_events_stripe_subscription_id ON public.billing_events(stripe_subscription_id);
CREATE INDEX idx_billing_events_event_type ON public.billing_events(stripe_event_type);
CREATE INDEX idx_billing_events_timestamp ON public.billing_events(stripe_event_timestamp DESC);
CREATE INDEX idx_billing_events_user_timestamp ON public.billing_events(user_id, stripe_event_timestamp DESC);
CREATE INDEX idx_billing_events_processing_status ON public.billing_events(processing_status);

-- Partial index for failed events (retry queue)
CREATE INDEX idx_billing_events_failed ON public.billing_events(stripe_event_id, processing_status, retry_count)
    WHERE processing_status = 'failed';

-- Partial index for pending events
CREATE INDEX idx_billing_events_pending ON public.billing_events(created_at, processing_status)
    WHERE processing_status = 'pending';

-- Enable RLS
ALTER TABLE public.billing_events ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own billing events"
    ON public.billing_events FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Service role has full access to billing_events"
    ON public.billing_events FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Function to log a Stripe webhook event
CREATE OR REPLACE FUNCTION public.log_billing_event(
    p_stripe_event_id TEXT,
    p_stripe_event_type TEXT,
    p_stripe_event_timestamp TIMESTAMP WITH TIME ZONE,
    p_event_data JSONB,
    p_user_id UUID DEFAULT NULL
)
RETURNS UUID AS $$
DECLARE
    v_billing_event_id UUID;
    v_subscription_id UUID;
    v_amount NUMERIC;
    v_invoice_total NUMERIC;
BEGIN
    -- Extract subscription ID from event data
    v_subscription_id := (
        SELECT id FROM public.subscriptions
        WHERE stripe_subscription_id = (p_event_data->'data'->'object'->>'subscription')
        LIMIT 1
    );

    -- Extract amount from event data
    v_amount := NULLIF(p_event_data->'data'->'object'->>'amount', 'NULL')::NUMERIC / 100.0;
    v_invoice_total := NULLIF(p_event_data->'data'->'object'->>'amount_paid', 'NULL')::NUMERIC / 100.0;

    INSERT INTO public.billing_events (
        stripe_event_id,
        stripe_event_type,
        stripe_event_timestamp,
        user_id,
        subscription_id,
        stripe_customer_id,
        stripe_subscription_id,
        stripe_invoice_id,
        stripe_payment_intent_id,
        event_data,
        amount,
        invoice_total,
        invoice_period_start,
        invoice_period_end
    )
    VALUES (
        p_stripe_event_id,
        p_stripe_event_type,
        p_stripe_event_timestamp,
        COALESCE(p_user_id, (
            SELECT user_id FROM public.subscriptions
            WHERE id = v_subscription_id
        )),
        v_subscription_id,
        p_event_data->'data'->'object'->>'customer',
        p_event_data->'data'->'object'->>'subscription',
        p_event_data->'data'->'object'->>'invoice',
        p_event_data->'data'->'object'->>'payment_intent',
        p_event_data,
        COALESCE(v_amount, v_invoice_total),
        v_invoice_total,
        (p_event_data->'data'->'object'->>'period_start')::TIMESTAMP WITH TIME ZONE,
        (p_event_data->'data'->'object'->>'period_end')::TIMESTAMP WITH TIME ZONE
    )
    ON CONFLICT (stripe_event_id) DO NOTHING
    RETURNING id INTO v_billing_event_id;

    RETURN v_billing_event_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get user's billing history
CREATE OR REPLACE FUNCTION public.get_billing_history(
    p_user_id UUID,
    p_limit INTEGER DEFAULT 50
)
RETURNS TABLE (
    event_id UUID,
    event_type TEXT,
    event_timestamp TIMESTAMP WITH TIME ZONE,
    amount NUMERIC,
    description TEXT,
    invoice_number TEXT,
    status TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        be.id AS event_id,
        be.stripe_event_type AS event_type,
        be.stripe_event_timestamp AS event_timestamp,
        be.amount,
        be.description,
        be.invoice_number,
        be.processing_status AS status
    FROM public.billing_events be
    WHERE be.user_id = p_user_id
        AND be.stripe_event_type IN (
            'invoice.payment_succeeded',
            'invoice.payment_failed',
            'charge.refunded',
            'subscription.created',
            'subscription.updated',
            'subscription.canceled'
        )
    ORDER BY be.stripe_event_timestamp DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get pending events for processing
CREATE OR REPLACE FUNCTION public.get_pending_billing_events(
    p_limit INTEGER DEFAULT 100
)
RETURNS TABLE (
    event_id UUID,
    stripe_event_id TEXT,
    stripe_event_type TEXT,
    event_data JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        be.id AS event_id,
        be.stripe_event_id,
        be.stripe_event_type,
        be.event_data
    FROM public.billing_events be
    WHERE be.processing_status = 'pending'
        AND be.retry_count < 5
        AND be.created_at > NOW() - INTERVAL '7 days'
    ORDER BY be.created_at ASC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to mark event as processed
CREATE OR REPLACE FUNCTION public.mark_billing_event_processed(
    p_event_id UUID,
    p_success BOOLEAN DEFAULT TRUE,
    p_error_message TEXT DEFAULT NULL
)
RETURNS VOID AS $$
BEGIN
    UPDATE public.billing_events
    SET
        processing_status = CASE WHEN p_success THEN 'processed' ELSE 'failed' END,
        processed_at = NOW(),
        error_message = p_error_message,
        retry_count = CASE WHEN p_success THEN retry_count ELSE retry_count + 1 END,
        last_retry_at = CASE WHEN NOT p_success THEN NOW() ELSE NULL END
    WHERE id = p_event_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get upcoming invoice info
CREATE OR REPLACE FUNCTION public.get_upcoming_invoice_info(
    p_user_id UUID
)
RETURNS TABLE (
    subscription_id UUID,
    current_period_end TIMESTAMP WITH TIME ZONE,
    estimated_amount NUMERIC,
    currency TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        s.id AS subscription_id,
        s.current_period_end,
        s.price_amount AS estimated_amount,
        s.currency
    FROM public.subscriptions s
    WHERE s.user_id = p_user_id
        AND s.status IN ('active', 'trialing')
        AND s.cancel_at_period_end = FALSE
    ORDER BY s.current_period_end ASC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.billing_events TO postgres, service_role;
GRANT SELECT ON public.billing_events TO authenticated;
GRANT EXECUTE ON FUNCTION public.log_billing_event TO service_role;
GRANT EXECUTE ON FUNCTION public.get_billing_history TO authenticated;
GRANT EXECUTE ON FUNCTION public.get_pending_billing_events TO service_role;
GRANT EXECUTE ON FUNCTION public.mark_billing_event_processed TO service_role;
GRANT EXECUTE ON FUNCTION public.get_upcoming_invoice_info TO authenticated;

-- Comments
COMMENT ON TABLE public.billing_events IS 'Log of Stripe webhook events for billing history and reconciliation';
COMMENT ON COLUMN public.billing_events.stripe_event_type IS 'Stripe event type: invoice.payment_succeeded, charge.refunded, etc.';
COMMENT ON COLUMN public.billing_events.processing_status IS 'pending, processed, failed, or ignored';
