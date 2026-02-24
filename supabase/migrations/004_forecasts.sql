-- Migration: Rent forecasts table
-- Description: AI-powered 3-6 month rent forecasts with confidence intervals
-- Dependencies: suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.forecasts (
    id BIGSERIAL PRIMARY KEY,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,
    forecast_date DATE NOT NULL,  -- Date the forecast is for
    forecast_horizon_months INTEGER NOT NULL CHECK (forecast_horizon_months IN (3, 6, 12)),
    property_type TEXT NOT NULL DEFAULT 'all' CHECK (property_type IN ('all', 'house', 'unit', 'townhouse')),
    bedrooms INTEGER CHECK (bedrooms IN (1, 2, 3, 4, 5)),

    -- Current/observed values
    current_median_rent NUMERIC(10, 2),  -- Latest observed median rent
    current_rent_low NUMERIC(10, 2),
    current_rent_high NUMERIC(10, 2),

    -- Forecasted values
    predicted_median_rent NUMERIC(10, 2) NOT NULL,
    predicted_rent_low NUMERIC(10, 2) NOT NULL,  -- Lower confidence bound
    predicted_rent_high NUMERIC(10, 2) NOT NULL, -- Upper confidence bound

    -- Confidence and accuracy metrics
    confidence_score NUMERIC(3, 2) CHECK (confidence_score BETWEEN 0 AND 1),  -- 0-1
    confidence_interval NUMERIC(5, 2),  -- Percentage, e.g., 5.0 for ±5%
    prediction_interval_lower NUMERIC(10, 2),
    prediction_interval_upper NUMERIC(10, 2),

    -- Model metadata
    model_version TEXT NOT NULL,  -- e.g., 'xgboost-v2.1'
    model_type TEXT DEFAULT 'xgboost',  -- 'xgboost', 'ensemble', 'prophet'
    training_data_last_updated DATE,

    -- Trend indicators
    trend_direction TEXT CHECK (trend_direction IN ('up', 'down', 'stable', 'uncertain')),
    trend_percent_change NUMERIC(5, 2),  -- Percentage change from current
    trend_strength TEXT CHECK (trend_strength IN ('weak', 'moderate', 'strong')),

    -- Additional metrics
    forecast_created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    generated_by TEXT DEFAULT 'etl',  -- 'etl', 'manual', 'api'
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Ensure one forecast per suburb+date+horizon+type
    UNIQUE(suburb_id, forecast_date, forecast_horizon_months, property_type, COALESCE(bedrooms, 0))
);

-- Create indexes for common queries
CREATE INDEX idx_forecasts_suburb_id ON public.forecasts(suburb_id);
CREATE INDEX idx_forecasts_forecast_date ON public.forecasts(forecast_date);
CREATE INDEX idx_forecasts_suburb_date ON public.forecasts(suburb_id, forecast_date DESC);
CREATE INDEX idx_forecasts_horizon ON public.forecasts(forecast_horizon_months);
CREATE INDEX idx_forecasts_property_type ON public.forecasts(property_type);
CREATE INDEX idx_forecasts_trend_direction ON public.forecasts(trend_direction);

-- Composite index for latest forecast queries
CREATE INDEX idx_forecasts_latest ON public.forecasts(suburb_id, property_type, COALESCE(bedrooms, 0), forecast_date DESC);

-- Partial index for active future forecasts
CREATE INDEX idx_forecasts_future ON public.forecasts(suburb_id, forecast_date)
    WHERE forecast_date >= CURRENT_DATE;

-- Enable RLS
ALTER TABLE public.forecasts ENABLE ROW LEVEL SECURITY;

-- RLS Policies
-- Authenticated users can view forecasts
CREATE POLICY "Authenticated users can view forecasts"
    ON public.forecasts FOR SELECT
    TO authenticated
    USING (TRUE);

-- Anonymous users have read-only access (for public suburb pages)
CREATE POLICY "Anonymous users can view forecasts"
    ON public.forecasts FOR SELECT
    TO anon
    USING (TRUE);

-- Service role can do everything
CREATE POLICY "Service role has full access to forecasts"
    ON public.forecasts FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_forecasts_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER forecasts_updated_at
    BEFORE UPDATE ON public.forecasts
    FOR EACH ROW
    EXECUTE FUNCTION update_forecasts_updated_at();

-- Function to get latest forecast for a suburb
CREATE OR REPLACE FUNCTION public.get_latest_forecast(
    p_suburb_id INTEGER,
    p_property_type TEXT DEFAULT 'all',
    p_bedrooms INTEGER DEFAULT NULL
)
RETURNS TABLE (
    forecast_date DATE,
    predicted_median_rent NUMERIC,
    predicted_rent_low NUMERIC,
    predicted_rent_high NUMERIC,
    confidence_score NUMERIC,
    trend_direction TEXT,
    trend_percent_change NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        f.forecast_date,
        f.predicted_median_rent,
        f.predicted_rent_low,
        f.predicted_rent_high,
        f.confidence_score,
        f.trend_direction,
        f.trend_percent_change
    FROM public.forecasts f
    WHERE f.suburb_id = p_suburb_id
        AND (p_property_type IS NULL OR f.property_type = p_property_type)
        AND (p_bedrooms IS NULL OR f.bedrooms = p_bedrooms)
        AND f.forecast_date >= CURRENT_DATE
    ORDER BY f.forecast_date ASC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get forecast history for charts
CREATE OR REPLACE FUNCTION public.get_forecast_history(
    p_suburb_id INTEGER,
    p_months INTEGER DEFAULT 12
)
RETURNS TABLE (
    forecast_date DATE,
    predicted_median_rent NUMERIC,
    predicted_rent_low NUMERIC,
    predicted_rent_high NUMERIC,
    current_median_rent NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        f.forecast_date,
        f.predicted_median_rent,
        f.predicted_rent_low,
        f.predicted_rent_high,
        f.current_median_rent
    FROM public.forecasts f
    WHERE f.suburb_id = p_suburb_id
        AND f.forecast_date >= CURRENT_DATE - INTERVAL '1 year'
        AND f.forecast_date <= CURRENT_DATE + INTERVAL '6 months'
    ORDER BY f.forecast_date ASC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.forecasts TO postgres, service_role;
GRANT SELECT ON public.forecasts TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_latest_forecast TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_forecast_history TO anon, authenticated;

-- Comments for documentation
COMMENT ON TABLE public.forecasts IS 'AI-powered rent forecasts with confidence intervals for 3-6 month predictions';
COMMENT ON COLUMN public.forecasts.confidence_score IS 'Model confidence (0-1), higher is more reliable';
COMMENT ON COLUMN public.forecasts.trend_percent_change IS 'Expected percentage change from current rent';
