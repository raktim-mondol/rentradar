-- Migration: Alerts table
-- Description: User-defined price and vacancy alerts
-- Dependencies: users (001_users.sql), suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.alerts (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,

    -- Alert configuration
    alert_name TEXT,  -- User-defined name
    alert_type TEXT NOT NULL CHECK (alert_type IN ('rent_above', 'rent_below', 'vacancy_below', 'vacancy_above', 'affordability_below', 'yield_above', 'custom')),

    -- Threshold values
    threshold_value NUMERIC(10, 2) NOT NULL,  -- Price/percentage threshold
    threshold_comparison TEXT CHECK (threshold_comparison IN ('less_than', 'greater_than', 'equal', 'percent_change')),

    -- Property filters (for rent alerts)
    property_type TEXT CHECK (property_type IN ('all', 'house', 'unit', 'townhouse')),
    bedrooms INTEGER CHECK (bedrooms IN (1, 2, 3, 4, 5)),

    -- Notification channels
    notify_in_app BOOLEAN DEFAULT TRUE,
    notify_email BOOLEAN DEFAULT TRUE,
    notify_push BOOLEAN DEFAULT FALSE,
    notify_sms BOOLEAN DEFAULT FALSE,

    -- Alert settings
    is_active BOOLEAN DEFAULT TRUE,
    is_once_only BOOLEAN DEFAULT FALSE,  -- Deactivate after first trigger
    cooldown_minutes INTEGER DEFAULT 60,  -- Minimum time between alerts

    -- Time-based constraints
    active_from TIME,
    active_until TIME,
    active_days TEXT[] DEFAULT ARRAY[1,2,3,4,5,6,7],  -- Days of week (1=Monday)

    -- Tracking
    last_triggered_at TIMESTAMP WITH TIME ZONE,
    trigger_count INTEGER DEFAULT 0,
    last_triggered_value NUMERIC(10, 2),

    -- Scheduled reports
    send_digest TEXT CHECK (send_digest IN ('immediate', 'daily', 'weekly', 'never')) DEFAULT 'immediate',
    digest_time TIME DEFAULT '09:00',

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_alerts_user_id ON public.alerts(user_id);
CREATE INDEX idx_alerts_suburb_id ON public.alerts(suburb_id);
CREATE INDEX idx_alerts_user_active ON public.alerts(user_id, is_active) WHERE is_active = TRUE;
CREATE INDEX idx_alerts_type ON public.alerts(alert_type);
CREATE INDEX idx_alerts_last_triggered ON public.alerts(last_triggered_at);
CREATE INDEX idx_alerts_user_suburb ON public.alerts(user_id, suburb_id, is_active);

-- Partial index for active alerts needing checks
CREATE INDEX idx_alerts_active_checks ON public.alerts(user_id, suburb_id, alert_type, threshold_value)
    WHERE is_active = TRUE;

-- Enable RLS
ALTER TABLE public.alerts ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own alerts"
    ON public.alerts FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own alerts"
    ON public.alerts FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own alerts"
    ON public.alerts FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete own alerts"
    ON public.alerts FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Service role has full access to alerts"
    ON public.alerts FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_alerts_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER alerts_updated_at
    BEFORE UPDATE ON public.alerts
    FOR EACH ROW
    EXECUTE FUNCTION update_alerts_updated_at();

-- Function to check if alert should trigger
CREATE OR REPLACE FUNCTION public.check_alert_trigger(
    p_alert_id BIGINT,
    p_current_value NUMERIC
)
RETURNS BOOLEAN AS $$
DECLARE
    v_alert RECORD;
    v_should_trigger BOOLEAN := FALSE;
    v_minutes_since_trigger INTEGER;
BEGIN
    SELECT * INTO v_alert
    FROM public.alerts
    WHERE id = p_alert_id AND is_active = TRUE;

    IF NOT FOUND THEN
        RETURN FALSE;
    END IF;

    -- Check cooldown
    IF v_alert.last_triggered_at IS NOT NULL THEN
        v_minutes_since_trigger := EXTRACT(EPOCH FROM (NOW() - v_alert.last_triggered_at)) / 60;
        IF v_minutes_since_trigger < v_alert.cooldown_minutes THEN
            RETURN FALSE;
        END IF;
    END IF;

    -- Check threshold
    CASE v_alert.threshold_comparison
        WHEN 'less_than' THEN
            v_should_trigger := (p_current_value < v_alert.threshold_value);
        WHEN 'greater_than' THEN
            v_should_trigger := (p_current_value > v_alert.threshold_value);
        WHEN 'equal' THEN
            v_should_trigger := (p_current_value = v_alert.threshold_value);
        ELSE
            v_should_trigger := FALSE;
    END CASE;

    RETURN v_should_trigger;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to create a quick alert
CREATE OR REPLACE FUNCTION public.create_alert(
    p_user_id UUID,
    p_suburb_id INTEGER,
    p_alert_type TEXT,
    p_threshold_value NUMERIC,
    p_alert_name TEXT DEFAULT NULL
)
RETURNS BIGINT AS $$
DECLARE
    v_alert_id BIGINT;
BEGIN
    INSERT INTO public.alerts (
        user_id,
        suburb_id,
        alert_type,
        threshold_value,
        alert_name,
        threshold_comparison
    )
    VALUES (
        p_user_id,
        p_suburb_id,
        p_alert_type,
        p_threshold_value,
        p_alert_name,
        CASE
            WHEN p_alert_type IN ('rent_below', 'vacancy_below', 'affordability_below') THEN 'less_than'
            ELSE 'greater_than'
        END
    )
    RETURNING id INTO v_alert_id;

    RETURN v_alert_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get active alerts for a suburb
CREATE OR REPLACE FUNCTION public.get_active_alerts_for_suburb(
    p_suburb_id INTEGER
)
RETURNS TABLE (
    alert_id BIGINT,
    user_id UUID,
    alert_type TEXT,
    threshold_value NUMERIC,
    threshold_comparison TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        a.id AS alert_id,
        a.user_id,
        a.alert_type,
        a.threshold_value,
        a.threshold_comparison
    FROM public.alerts a
    WHERE a.suburb_id = p_suburb_id
        AND a.is_active = TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.alerts TO postgres, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.alerts TO authenticated;
GRANT EXECUTE ON FUNCTION public.check_alert_trigger TO service_role;
GRANT EXECUTE ON FUNCTION public.create_alert TO authenticated;
GRANT EXECUTE ON FUNCTION public.get_active_alerts_for_suburb TO service_role;

-- Comments
COMMENT ON TABLE public.alerts IS 'User-defined alerts for price and vacancy changes';
COMMENT ON COLUMN public.alerts.cooldown_minutes IS 'Minimum minutes between alert triggers to prevent spam';
COMMENT ON COLUMN public.alerts.is_once_only IS 'If true, alert deactivates after first trigger';
