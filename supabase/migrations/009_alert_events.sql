-- Migration: Alert events table (alert history/log)
-- Description: Records of triggered alerts for history and analytics
-- Dependencies: alerts (008_alerts.sql)

CREATE TABLE IF NOT EXISTS public.alert_events (
    id BIGSERIAL PRIMARY KEY,
    alert_id BIGINT NOT NULL REFERENCES public.alerts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL,  -- Denormalized for quick queries

    -- Trigger details
    triggered_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    alert_type TEXT NOT NULL,
    suburb_id INTEGER NOT NULL,
    suburb_name TEXT NOT NULL,

    -- Value that triggered the alert
    triggered_value NUMERIC(10, 2) NOT NULL,
    threshold_value NUMERIC(10, 2) NOT NULL,
    threshold_comparison TEXT NOT NULL,

    -- Context data
    property_type TEXT,
    bedrooms INTEGER,

    -- Notification delivery status
    notification_channels TEXT[] DEFAULT ARRAY['in_app'],  -- Channels attempted
    delivery_status TEXT DEFAULT 'pending' CHECK (delivery_status IN ('pending', 'sent', 'failed', 'partial')),

    -- Individual channel status
    in_app_delivered BOOLEAN DEFAULT FALSE,
    in_app_viewed_at TIMESTAMP WITH TIME ZONE,
    email_delivered BOOLEAN DEFAULT FALSE,
    email_sent_at TIMESTAMP WITH TIME ZONE,
    email_opened_at TIMESTAMP WITH TIME ZONE,
    push_delivered BOOLEAN DEFAULT FALSE,
    push_sent_at TIMESTAMP WITH TIME ZONE,
    sms_delivered BOOLEAN DEFAULT FALSE,
    sms_sent_at TIMESTAMP WITH TIME ZONE,

    -- Error tracking
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    last_retry_at TIMESTAMP WITH TIME ZONE,

    -- User engagement
    clicked_at TIMESTAMP WITH TIME ZONE,  -- When user clicked to view details
    dismissed_at TIMESTAMP WITH TIME ZONE,  -- When user dismissed the alert

    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_alert_events_alert_id ON public.alert_events(alert_id);
CREATE INDEX idx_alert_events_user_id ON public.alert_events(user_id);
CREATE INDEX idx_alert_events_suburb_id ON public.alert_events(suburb_id);
CREATE INDEX idx_alert_events_triggered_at ON public.alert_events(triggered_at DESC);
CREATE INDEX idx_alert_events_user_triggered ON public.alert_events(user_id, triggered_at DESC);
CREATE INDEX idx_alert_events_delivery_status ON public.alert_events(delivery_status);
CREATE INDEX idx_alert_events_alert_type ON public.alert_events(alert_type);

-- Partial index for undelivered alerts (retry queue)
CREATE INDEX idx_alert_events_pending_delivery ON public.alert_events(triggered_at, delivery_status)
    WHERE delivery_status IN ('pending', 'failed');

-- Partial index for alerts needing to be sent
CREATE INDEX idx_alert_events_email_pending ON public.alert_events(id)
    WHERE email_delivered = FALSE AND notification_channels @> ARRAY['email']::TEXT[];

-- Partial index for unviewed in-app alerts
CREATE INDEX idx_alert_events_unviewed ON public.alert_events(user_id, in_app_delivered, in_app_viewed_at)
    WHERE in_app_delivered = TRUE AND in_app_viewed_at IS NULL;

-- Enable RLS
ALTER TABLE public.alert_events ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own alert events"
    ON public.alert_events FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Service role has full access to alert_events"
    ON public.alert_events FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Function to log an alert trigger
CREATE OR REPLACE FUNCTION public.log_alert_trigger(
    p_alert_id BIGINT,
    p_triggered_value NUMERIC,
    p_suburb_id INTEGER,
    p_suburb_name TEXT,
    p_property_type TEXT DEFAULT NULL,
    p_bedrooms INTEGER DEFAULT NULL
)
RETURNS BIGINT AS $$
DECLARE
    v_alert RECORD;
    v_event_id BIGINT;
BEGIN
    -- Get alert details
    SELECT a.*, u.id as user_id
    INTO v_alert
    FROM public.alerts a
    JOIN public.users u ON u.id = a.user_id
    WHERE a.id = p_alert_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Alert not found: %', p_alert_id;
    END IF;

    -- Create alert event
    INSERT INTO public.alert_events (
        alert_id,
        user_id,
        alert_type,
        suburb_id,
        suburb_name,
        triggered_value,
        threshold_value,
        threshold_comparison,
        property_type,
        bedrooms,
        notification_channels,
        delivery_status
    )
    VALUES (
        p_alert_id,
        v_alert.user_id,
        v_alert.alert_type,
        p_suburb_id,
        p_suburb_name,
        p_triggered_value,
        v_alert.threshold_value,
        v_alert.threshold_comparison,
        p_property_type,
        p_bedrooms,
        ARRAY[
            CASE WHEN v_alert.notify_in_app THEN 'in_app' END,
            CASE WHEN v_alert.notify_email THEN 'email' END,
            CASE WHEN v_alert.notify_push THEN 'push' END,
            CASE WHEN v_alert.notify_sms THEN 'sms' END
        ] FILTER (WHERE elements IS NOT NULL),
        'pending'
    )
    RETURNING id INTO v_event_id;

    -- Update alert tracking
    UPDATE public.alerts
    SET
        last_triggered_at = NOW(),
        trigger_count = trigger_count + 1,
        last_triggered_value = p_triggered_value
    WHERE id = p_alert_id;

    -- Deactivate once-only alerts
    IF v_alert.is_once_only THEN
        UPDATE public.alerts
        SET is_active = FALSE
        WHERE id = p_alert_id;
    END IF;

    RETURN v_event_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to mark notification as delivered
CREATE OR REPLACE FUNCTION public.mark_notification_delivered(
    p_event_id BIGINT,
    p_channel TEXT
)
RETURNS VOID AS $$
BEGIN
    CASE p_channel
        WHEN 'in_app' THEN
            UPDATE public.alert_events
            SET in_app_delivered = TRUE, in_app_viewed_at = NOW()
            WHERE id = p_event_id;
        WHEN 'email' THEN
            UPDATE public.alert_events
            SET email_delivered = TRUE, email_sent_at = NOW()
            WHERE id = p_event_id;
        WHEN 'push' THEN
            UPDATE public.alert_events
            SET push_delivered = TRUE, push_sent_at = NOW()
            WHERE id = p_event_id;
        WHEN 'sms' THEN
            UPDATE public.alert_events
            SET sms_delivered = TRUE, sms_sent_at = NOW()
            WHERE id = p_event_id;
    END CASE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get user's unread alerts
CREATE OR REPLACE FUNCTION public.get_user_unread_alerts(
    p_user_id UUID,
    p_limit INTEGER DEFAULT 50
)
RETURNS TABLE (
    event_id BIGINT,
    alert_id BIGINT,
    alert_type TEXT,
    suburb_name TEXT,
    triggered_value NUMERIC,
    threshold_value NUMERIC,
    triggered_at TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        ae.id AS event_id,
        ae.alert_id,
        ae.alert_type,
        ae.suburb_name,
        ae.triggered_value,
        ae.threshold_value,
        ae.triggered_at
    FROM public.alert_events ae
    WHERE ae.user_id = p_user_id
        AND ae.in_app_delivered = TRUE
        AND ae.in_app_viewed_at IS NULL
        AND ae.dismissed_at IS NULL
    ORDER BY ae.triggered_at DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to mark alert as viewed
CREATE OR REPLACE FUNCTION public.mark_alert_viewed(
    p_event_id BIGINT
)
RETURNS VOID AS $$
BEGIN
    UPDATE public.alert_events
    SET in_app_viewed_at = NOW()
    WHERE id = p_event_id
        AND in_app_viewed_at IS NULL;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.alert_events TO postgres, service_role;
GRANT SELECT ON public.alert_events TO authenticated;
GRANT EXECUTE ON FUNCTION public.log_alert_trigger TO service_role;
GRANT EXECUTE ON FUNCTION public.mark_notification_delivered TO service_role;
GRANT EXECUTE ON FUNCTION public.get_user_unread_alerts TO authenticated;
GRANT EXECUTE ON FUNCTION public.mark_alert_viewed TO authenticated;

-- Comments
COMMENT ON TABLE public.alert_events IS 'History log of triggered alerts with delivery status';
COMMENT ON COLUMN public.alert_events.in_app_viewed_at IS 'Timestamp when user viewed the in-app notification';
COMMENT ON COLUMN public.alert_events.delivery_status IS 'pending, sent, failed, or partial delivery';
