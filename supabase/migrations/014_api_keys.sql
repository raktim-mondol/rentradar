-- Migration: API keys table for B2B white-label API
-- Description: API keys for agency/developer access to RentRadar B2B API
-- Dependencies: users (001_users.sql)

CREATE TABLE IF NOT EXISTS public.api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Key details
    key_hash TEXT NOT NULL UNIQUE,  -- SHA-256 hash of the API key
    key_prefix TEXT NOT NULL,       -- First 8 chars for identification (pk_live_...)
    key_name TEXT NOT NULL,         -- User-friendly name
    key_type TEXT DEFAULT 'test' CHECK (key_type IN ('test', 'live')),

    -- Plan and limits
    plan_tier TEXT NOT NULL DEFAULT 'standard' CHECK (plan_tier IN ('standard', 'premium', 'enterprise')),
    monthly_quota INTEGER NOT NULL,  -- Requests per month
    daily_quota INTEGER,              -- Requests per day (optional)
    hourly_quota INTEGER,             -- Requests per hour (optional)

    -- Usage tracking
    usage_count INTEGER DEFAULT 0,
    usage_last_reset TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    usage_month_total INTEGER DEFAULT 0,
    usage_month_last_reset DATE DEFAULT CURRENT_DATE,

    -- Rate limiting
    rate_limit_per_minute INTEGER DEFAULT 60,
    rate_limit_per_hour INTEGER DEFAULT 1000,
    rate_limit_per_day INTEGER DEFAULT 10000,

    -- Access control
    allowed_endpoints TEXT[],         -- NULL = all endpoints
    allowed_ip_ranges TEXT[],         -- IP whitelist (CIDR notation)
    allowed_origins TEXT[],           -- CORS origins

    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    is_revoked BOOLEAN DEFAULT FALSE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    revoke_reason TEXT,

    -- Expiration
    expires_at TIMESTAMP WITH TIME ZONE,  -- NULL = no expiration

    -- Security
    last_used_at TIMESTAMP WITH TIME ZONE,
    last_used_from TEXT,               -- IP address of last use

    -- Metadata
    description TEXT,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_api_keys_user_id ON public.api_keys(user_id);
CREATE INDEX idx_api_keys_key_hash ON public.api_keys(key_hash);
CREATE INDEX idx_api_keys_key_prefix ON public.api_keys(key_prefix);
CREATE INDEX idx_api_keys_key_type ON public.api_keys(key_type);
CREATE INDEX idx_api_keys_is_active ON public.api_keys(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_api_keys_user_active ON public.api_keys(user_id, is_active);

-- Partial index for non-expired keys
CREATE INDEX idx_api_keys_valid ON public.api_keys(user_id, is_active)
    WHERE is_active = TRUE AND (expires_at IS NULL OR expires_at > NOW());

-- Enable RLS
ALTER TABLE public.api_keys ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own API keys"
    ON public.api_keys FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own API keys"
    ON public.api_keys FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own API keys"
    ON public.api_keys FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own API keys"
    ON public.api_keys FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Service role has full access to api_keys"
    ON public.api_keys FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_api_keys_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER api_keys_updated_at
    BEFORE UPDATE ON public.api_keys
    FOR EACH ROW
    EXECUTE FUNCTION update_api_keys_updated_at();

-- Function to generate a new API key
CREATE OR REPLACE FUNCTION public.create_api_key(
    p_user_id UUID,
    p_key_name TEXT,
    p_plan_tier TEXT DEFAULT 'standard',
    p_key_type TEXT DEFAULT 'test'
)
RETURNS TABLE (
    key_id UUID,
    api_key TEXT,
    key_prefix TEXT
) AS $$
DECLARE
    v_key_id UUID;
    v_raw_key TEXT;
    v_key_prefix TEXT;
    v_key_hash TEXT;
    v_quota INTEGER;
BEGIN
    -- Set quota based on plan
    v_quota := CASE p_plan_tier
        WHEN 'standard' THEN 10000
        WHEN 'premium' THEN 100000
        WHEN 'enterprise' THEN 1000000
        ELSE 10000
    END;

    -- Generate API key: pk_live_<random 32 chars>
    v_raw_key := 'pk_' || p_key_type || '_' || encode(gen_random_bytes(24), 'base64');
    v_raw_key := replace(v_raw_key, '/', '_');  -- Replace / with _
    v_raw_key := replace(v_raw_key, '+', '-');  -- Replace + with -
    v_key_prefix := substring(v_raw_key FROM 1 FOR 20);

    -- Hash the key for storage
    v_key_hash := encode(digest(v_raw_key, 'sha256'), 'hex');

    -- Insert into database
    INSERT INTO public.api_keys (
        user_id,
        key_hash,
        key_prefix,
        key_name,
        key_type,
        plan_tier,
        monthly_quota,
        rate_limit_per_minute,
        rate_limit_per_hour,
        rate_limit_per_day
    )
    VALUES (
        p_user_id,
        v_key_hash,
        v_key_prefix,
        p_key_name,
        p_key_type,
        p_plan_tier,
        v_quota,
        CASE WHEN p_plan_tier = 'enterprise' THEN 1000 ELSE 60 END,
        CASE WHEN p_plan_tier = 'enterprise' THEN 10000 ELSE 1000 END,
        CASE WHEN p_plan_tier = 'enterprise' THEN 100000 ELSE 10000 END
    )
    RETURNING id INTO v_key_id;

    RETURN QUERY SELECT v_key_id, v_raw_key, v_key_prefix;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to validate an API key
CREATE OR REPLACE FUNCTION public.validate_api_key(
    p_provided_key TEXT
)
RETURNS TABLE (
    key_id UUID,
    user_id UUID,
    is_valid BOOLEAN,
    reason TEXT
) AS $$
DECLARE
    v_key_hash TEXT;
    v_key_record RECORD;
BEGIN
    -- Hash the provided key
    v_key_hash := encode(digest(p_provided_key, 'sha256'), 'hex');

    -- Look up the key
    SELECT * INTO v_key_record
    FROM public.api_keys
    WHERE key_hash = v_key_hash
        AND is_active = TRUE
        AND is_revoked = FALSE
        AND (expires_at IS NULL OR expires_at > NOW());

    IF NOT FOUND THEN
        RETURN QUERY SELECT NULL::UUID, NULL::UUID, FALSE::BOOLEAN, 'Invalid or expired API key'::TEXT;
        RETURN;
    END IF;

    RETURN QUERY SELECT v_key_record.id, v_key_record.user_id, TRUE::BOOLEAN, NULL::TEXT;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check rate limits
CREATE OR REPLACE FUNCTION public.check_rate_limit(
    p_key_id UUID,
    p_window TEXT DEFAULT 'minute'
)
RETURNS TABLE (
    allowed BOOLEAN,
    remaining INTEGER,
    reset_at TIMESTAMP WITH TIME ZONE
) AS $$
DECLARE
    v_key_record RECORD;
    v_limit INTEGER;
    v_reset_time TIMESTAMP WITH TIME ZONE;
BEGIN
    -- Get key details
    SELECT * INTO v_key_record
    FROM public.api_keys
    WHERE id = p_key_id AND is_active = TRUE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 0, NOW() + INTERVAL '1 hour';
        RETURN;
    END IF;

    -- Determine limit based on window
    CASE p_window
        WHEN 'minute' THEN
            v_limit := v_key_record.rate_limit_per_minute;
            v_reset_time := date_trunc('minute', NOW()) + INTERVAL '1 minute';
        WHEN 'hour' THEN
            v_limit := v_key_record.rate_limit_per_hour;
            v_reset_time := date_trunc('hour', NOW()) + INTERVAL '1 hour';
        WHEN 'day' THEN
            v_limit := v_key_record.rate_limit_per_day;
            v_reset_time := date_trunc('day', NOW()) + INTERVAL '1 day';
        ELSE
            v_limit := v_key_record.rate_limit_per_minute;
            v_reset_time := date_trunc('minute', NOW()) + INTERVAL '1 minute';
    END CASE;

    -- Check if within limit (simple counter approach)
    IF v_key_record.usage_count < v_limit THEN
        -- Increment counter (this would need proper rate limiting in production)
        UPDATE public.api_keys
        SET usage_count = usage_count + 1,
            last_used_at = NOW()
        WHERE id = p_key_id;

        RETURN QUERY SELECT TRUE, v_limit - v_key_record.usage_count - 1, v_reset_time;
    ELSE
        RETURN QUERY SELECT FALSE, 0, v_reset_time;
    END IF;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to revoke an API key
CREATE OR REPLACE FUNCTION public.revoke_api_key(
    p_key_id UUID,
    p_reason TEXT DEFAULT NULL
)
RETURNS BOOLEAN AS $$
BEGIN
    UPDATE public.api_keys
    SET
        is_revoked = TRUE,
        revoked_at = NOW(),
        revoke_reason = p_reason,
        is_active = FALSE
    WHERE id = p_key_id;
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.api_keys TO postgres, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.api_keys TO authenticated;
GRANT EXECUTE ON FUNCTION public.create_api_key TO authenticated;
GRANT EXECUTE ON FUNCTION public.validate_api_key TO service_role;
GRANT EXECUTE ON FUNCTION public.check_rate_limit TO service_role;
GRANT EXECUTE ON FUNCTION public.revoke_api_key TO authenticated;

-- Comments
COMMENT ON TABLE public.api_keys IS 'API keys for B2B white-label API access';
COMMENT ON COLUMN public.api_keys.key_hash IS 'SHA-256 hash of the API key (never store plain keys)';
COMMENT ON COLUMN public.api_keys.key_prefix IS 'First characters of key for identification (e.g., pk_live_xxx)';
