-- Migration: Subscriptions table for Stripe billing integration
-- Description: User subscription plans and billing status
-- Dependencies: users (001_users.sql)

CREATE TABLE IF NOT EXISTS public.subscriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Stripe IDs
    stripe_customer_id TEXT NOT NULL,
    stripe_subscription_id TEXT UNIQUE NOT NULL,
    stripe_price_id TEXT,
    stripe_product_id TEXT,

    -- Plan details
    plan_type TEXT NOT NULL CHECK (plan_type IN ('free', 'premium_renter', 'landlord', 'investor', 'agency')),
    plan_tier TEXT NOT NULL CHECK (plan_tier IN ('free', 'premium', 'agency')),
    billing_interval TEXT CHECK (billing_interval IN ('month', 'year')),

    -- Pricing
    price_amount NUMERIC(10, 2),      -- Amount in AUD
    currency TEXT DEFAULT 'aud',

    -- Status (Stripe statuses)
    status TEXT NOT NULL CHECK (status IN (
        'incomplete', 'incomplete_expired', 'trialing', 'active',
        'past_due', 'canceled', 'unpaid', 'paused'
    )),

    -- Trial period
    trial_start TIMESTAMP WITH TIME ZONE,
    trial_end TIMESTAMP WITH TIME ZONE,

    -- Current period
    current_period_start TIMESTAMP WITH TIME ZONE,
    current_period_end TIMESTAMP WITH TIME ZONE,

    -- Cancellation
    cancel_at_period_end BOOLEAN DEFAULT FALSE,
    cancel_at TIMESTAMP WITH TIME ZONE,
    canceled_at TIMESTAMP WITH TIME ZONE,

    -- Pause state
    pause_collection TEXT,  -- 'void', 'keep_as_draft', etc.

    -- Discounts
    coupon_id TEXT,
    discount_percent NUMERIC(5, 2),
    discount_amount NUMERIC(10, 2),

    -- Features and limits
    features JSONB DEFAULT '{
        "forecasts_per_month": 10,
        "saved_suburbs": 5,
        "alerts": 5,
        "api_access": false,
        "export_reports": false,
        "priority_support": false
    }'::jsonb,

    -- Usage tracking
    forecasts_used INTEGER DEFAULT 0,
    forecasts_reset_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Metadata
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- One active subscription per user
    UNIQUE(user_id, status) WHERE status IN ('active', 'trialing')
);

-- Create indexes
CREATE INDEX idx_subscriptions_user_id ON public.subscriptions(user_id);
CREATE INDEX idx_subscriptions_stripe_customer_id ON public.subscriptions(stripe_customer_id);
CREATE INDEX idx_subscriptions_stripe_subscription_id ON public.subscriptions(stripe_subscription_id);
CREATE INDEX idx_subscriptions_status ON public.subscriptions(status);
CREATE INDEX idx_subscriptions_plan_type ON public.subscriptions(plan_type);
CREATE INDEX idx_subscriptions_current_period_end ON public.subscriptions(current_period_end)
    WHERE status IN ('active', 'trialing');

-- Partial index for active subscriptions
CREATE INDEX idx_subscriptions_active ON public.subscriptions(user_id, status)
    WHERE status IN ('active', 'trialing');

-- Partial index for subscriptions ending soon
CREATE INDEX idx_subscriptions_renewing_soon ON public.subscriptions(user_id, current_period_end)
    WHERE status = 'active'
        AND cancel_at_period_end = FALSE
        AND current_period_end BETWEEN NOW() AND NOW() + INTERVAL '7 days';

-- Enable RLS
ALTER TABLE public.subscriptions ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own subscriptions"
    ON public.subscriptions FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Service role has full access to subscriptions"
    ON public.subscriptions FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_subscriptions_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER subscriptions_updated_at
    BEFORE UPDATE ON public.subscriptions
    FOR EACH ROW
    EXECUTE FUNCTION update_subscriptions_updated_at();

-- Function to create or update subscription from Stripe webhook
CREATE OR REPLACE FUNCTION public.handle_stripe_subscription(
    p_user_id UUID,
    p_stripe_customer_id TEXT,
    p_stripe_subscription_id TEXT,
    p_stripe_price_id TEXT,
    p_status TEXT,
    p_current_period_start TIMESTAMP WITH TIME ZONE,
    p_current_period_end TIMESTAMP WITH TIME ZONE,
    p_plan_type TEXT
)
RETURNS UUID AS $$
DECLARE
    v_subscription_id UUID;
    v_price_amount NUMERIC;
    v_billing_interval TEXT;
BEGIN
    -- Determine plan details from price_id
    -- This would typically look up from a prices configuration
    v_price_amount := 29.00;  -- Default
    v_billing_interval := 'month';

    INSERT INTO public.subscriptions (
        user_id,
        stripe_customer_id,
        stripe_subscription_id,
        stripe_price_id,
        status,
        current_period_start,
        current_period_end,
        plan_type,
        plan_tier,
        price_amount,
        billing_interval,
        features
    )
    VALUES (
        p_user_id,
        p_stripe_customer_id,
        p_stripe_subscription_id,
        p_stripe_price_id,
        p_status,
        p_current_period_start,
        p_current_period_end,
        p_plan_type,
        CASE
            WHEN p_plan_type = 'free' THEN 'free'
            WHEN p_plan_type = 'agency' THEN 'agency'
            ELSE 'premium'
        END,
        v_price_amount,
        v_billing_interval,
        CASE p_plan_type
            WHEN 'free' THEN '{"forecasts_per_month": 10, "saved_suburbs": 5, "alerts": 5, "api_access": false, "export_reports": false, "priority_support": false}'::jsonb
            WHEN 'agency' THEN '{"forecasts_per_month": -1, "saved_suburbs": -1, "alerts": -1, "api_access": true, "export_reports": true, "priority_support": true}'::jsonb
            ELSE '{"forecasts_per_month": 100, "saved_suburbs": 50, "alerts": 50, "api_access": false, "export_reports": true, "priority_support": false}'::jsonb
        END
    )
    ON CONFLICT (stripe_subscription_id)
    DO UPDATE SET
        status = EXCLUDED.status,
        current_period_start = EXCLUDED.current_period_start,
        current_period_end = EXCLUDED.current_period_end,
        stripe_price_id = EXCLUDED.stripe_price_id,
        updated_at = NOW()
    RETURNING id INTO v_subscription_id;

    -- Update user's subscription tier
    UPDATE public.users
    SET subscription_tier = (
        CASE p_status
            WHEN 'active' THEN
                CASE p_plan_type
                    WHEN 'free' THEN 'free'
                    WHEN 'agency' THEN 'agency'
                    ELSE 'premium'
                END
            ELSE 'free'
        END
    )
    WHERE id = p_user_id;

    RETURN v_subscription_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get current subscription for a user
CREATE OR REPLACE FUNCTION public.get_user_subscription(
    p_user_id UUID
)
RETURNS TABLE (
    subscription_id UUID,
    plan_type TEXT,
    plan_tier TEXT,
    status TEXT,
    current_period_end TIMESTAMP WITH TIME ZONE,
    is_trial BOOLEAN,
    cancel_at_period_end BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        s.id AS subscription_id,
        s.plan_type,
        s.plan_tier,
        s.status,
        s.current_period_end,
        (s.status = 'trialing') AS is_trial,
        s.cancel_at_period_end
    FROM public.subscriptions s
    WHERE s.user_id = p_user_id
        AND s.status IN ('active', 'trialing')
    ORDER BY s.created_at DESC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check if user has access to a feature
CREATE OR REPLACE FUNCTION public.has_feature_access(
    p_user_id UUID,
    p_feature TEXT
)
RETURNS BOOLEAN AS $$
DECLARE
    v_features JSONB;
    v_subscription_tier TEXT;
BEGIN
    -- Get user's subscription tier and features
    SELECT u.subscription_tier, s.features
    INTO v_subscription_tier, v_features
    FROM public.users u
    LEFT JOIN public.subscriptions s ON s.user_id = u.id AND s.status IN ('active', 'trialing')
    WHERE u.id = p_user_id;

    IF v_subscription_tier = 'free' THEN
        -- Free tier has limited access
        RETURN p_feature IN ('saved_suburbs', 'alerts');
    END IF;

    -- Check features JSONB
    IF v_features IS NOT NULL THEN
        RETURN COALESCE((v_features->>p_feature)::BOOLEAN, FALSE);
    END IF;

    -- Premium/agency defaults
    RETURN v_subscription_tier IN ('premium', 'agency');
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to reset monthly usage counters
CREATE OR REPLACE FUNCTION public.reset_monthly_usage()
RETURNS VOID AS $$
BEGIN
    UPDATE public.subscriptions
    SET
        forecasts_used = 0,
        forecasts_reset_at = NOW()
    WHERE status IN ('active', 'trialing')
        AND forecasts_reset_at < date_trunc('month', NOW());
END;
$$ LANGUAGE plpgsql;

-- Grant permissions
GRANT ALL ON public.subscriptions TO postgres, service_role;
GRANT SELECT ON public.subscriptions TO authenticated;
GRANT EXECUTE ON FUNCTION public.handle_stripe_subscription TO service_role;
GRANT EXECUTE ON FUNCTION public.get_user_subscription TO authenticated;
GRANT EXECUTE ON FUNCTION public.has_feature_access TO authenticated;
GRANT EXECUTE ON FUNCTION public.reset_monthly_usage TO service_role;

-- Comments
COMMENT ON TABLE public.subscriptions IS 'User subscription plans and billing status from Stripe';
COMMENT ON COLUMN public.subscriptions.status IS 'Stripe subscription status: active, trialing, past_due, canceled, etc.';
COMMENT ON COLUMN public.subscriptions.features IS 'JSONB object defining plan limits and enabled features';
