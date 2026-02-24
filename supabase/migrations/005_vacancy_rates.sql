-- Migration: Vacancy rates table
-- Description: Historical and current vacancy rates for suburbs
-- Dependencies: suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.vacancy_rates (
    id BIGSERIAL PRIMARY KEY,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,
    record_date DATE NOT NULL,  -- The date this vacancy rate is for
    reporting_period_start DATE NOT NULL,  -- Start of period (e.g., month start)
    reporting_period_end DATE NOT NULL,    -- End of period (e.g., month end)

    -- Vacancy metrics
    vacancy_rate NUMERIC(5, 2) NOT NULL,  -- Percentage, e.g., 2.5 for 2.5%
    vacancy_rate_change NUMERIC(5, 2),     -- Change from previous period (%)
    total_rental_properties INTEGER,        -- Total rental stock
    vacant_properties INTEGER,              -- Number of vacant properties

    -- Supply and demand indicators
    rental_listings_count INTEGER DEFAULT 0,     -- Current active listings
    rental_listings_change NUMERIC(5, 2),        -- Change from previous period (%)
    days_on_market NUMERIC(5, 1),                -- Average days to rent
    days_on_market_change NUMERIC(5, 2),         -- Change from previous period (%)

    -- Market classification
    market_tightness TEXT CHECK (market_tightness IN ('tight', 'balanced', 'oversupplied')),
    vacancy_score NUMERIC(3, 2) CHECK (vacancy_score BETWEEN 0 AND 1),  -- 0=tight, 1=oversupplied

    -- Data source
    data_source TEXT DEFAULT 'domain',  -- 'domain', 'proptrack', 'corelogic', 'abs'
    data_quality_score NUMERIC(3, 2) DEFAULT 1.00,

    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Ensure one record per suburb per date
    UNIQUE(suburb_id, record_date)
);

-- Create indexes for common queries
CREATE INDEX idx_vacancy_rates_suburb_id ON public.vacancy_rates(suburb_id);
CREATE INDEX idx_vacancy_rates_record_date ON public.vacancy_rates(record_date);
CREATE INDEX idx_vacancy_rates_suburb_date ON public.vacancy_rates(suburb_id, record_date DESC);
CREATE INDEX idx_vacancy_rates_market_tightness ON public.vacancy_rates(market_tightness);

-- Composite index for latest rates
CREATE INDEX idx_vacancy_rates_latest ON public.vacancy_rates(suburb_id, record_date DESC)
    WHERE record_date <= CURRENT_DATE;

-- Partial index for tight markets (common query for alerts)
CREATE INDEX idx_vacancy_rates_tight ON public.vacancy_rates(suburb_id, vacancy_rate)
    WHERE market_tightness = 'tight';

-- Partial index for date range queries
CREATE INDEX idx_vacancy_rates_date_range ON public.vacancy_rates(suburb_id, record_date)
    WHERE record_date >= (CURRENT_DATE - INTERVAL '2 years');

-- Enable RLS
ALTER TABLE public.vacancy_rates ENABLE ROW LEVEL SECURITY;

-- RLS Policies
-- Authenticated users can view vacancy rates
CREATE POLICY "Authenticated users can view vacancy rates"
    ON public.vacancy_rates FOR SELECT
    TO authenticated
    USING (TRUE);

-- Anonymous users can view (public data)
CREATE POLICY "Anonymous users can view vacancy rates"
    ON public.vacancy_rates FOR SELECT
    TO anon
    USING (TRUE);

-- Service role has full access
CREATE POLICY "Service role has full access to vacancy rates"
    ON public.vacancy_rates FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_vacancy_rates_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER vacancy_rates_updated_at
    BEFORE UPDATE ON public.vacancy_rates
    FOR EACH ROW
    EXECUTE FUNCTION update_vacancy_rates_updated_at();

-- Function to get latest vacancy rate for a suburb
CREATE OR REPLACE FUNCTION public.get_latest_vacancy_rate(
    p_suburb_id INTEGER
)
RETURNS TABLE (
    record_date DATE,
    vacancy_rate NUMERIC,
    vacancy_rate_change NUMERIC,
    market_tightness TEXT,
    rental_listings_count INTEGER,
    days_on_market NUMERIC,
    vacancy_score NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        vr.record_date,
        vr.vacancy_rate,
        vr.vacancy_rate_change,
        vr.market_tightness,
        vr.rental_listings_count,
        vr.days_on_market,
        vr.vacancy_score
    FROM public.vacancy_rates vr
    WHERE vr.suburb_id = p_suburb_id
        AND vr.record_date <= CURRENT_DATE
    ORDER BY vr.record_date DESC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get vacancy rate history for charts
CREATE OR REPLACE FUNCTION public.get_vacancy_history(
    p_suburb_id INTEGER,
    p_months INTEGER DEFAULT 24
)
RETURNS TABLE (
    record_date DATE,
    vacancy_rate NUMERIC,
    market_tightness TEXT,
    rental_listings_count INTEGER,
    days_on_market NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        vr.record_date,
        vr.vacancy_rate,
        vr.market_tightness,
        vr.rental_listings_count,
        vr.days_on_market
    FROM public.vacancy_rates vr
    WHERE vr.suburb_id = p_suburb_id
        AND vr.record_date >= CURRENT_DATE - (p_months || ' months')::INTERVAL
    ORDER BY vr.record_date ASC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to calculate market tightness classification
CREATE OR REPLACE FUNCTION public.classify_market_tightness(p_vacancy_rate NUMERIC)
RETURNS TEXT AS $$
BEGIN
    IF p_vacancy_rate < 1.5 THEN
        RETURN 'tight';
    ELSIF p_vacancy_rate < 3.0 THEN
        RETURN 'balanced';
    ELSE
        RETURN 'oversupplied';
    END IF;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Trigger to auto-classify market tightness
CREATE OR REPLACE FUNCTION auto_classify_vacancy_market()
RETURNS TRIGGER AS $$
BEGIN
    NEW.market_tightness := public.classify_market_tightness(NEW.vacancy_rate);
    NEW.vacancy_score := LEAST(1.0, GREATEST(0.0, (NEW.vacancy_rate - 0.5) / 4.5));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER vacancy_rates_auto_classify
    BEFORE INSERT OR UPDATE OF vacancy_rate ON public.vacancy_rates
    FOR EACH ROW
    EXECUTE FUNCTION auto_classify_vacancy_market();

-- Grant permissions
GRANT ALL ON public.vacancy_rates TO postgres, service_role;
GRANT SELECT ON public.vacancy_rates TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_latest_vacancy_rate TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_vacancy_history TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.classify_market_tightness TO anon, authenticated;

-- Comments
COMMENT ON TABLE public.vacancy_rates IS 'Historical and current vacancy rates for Australian suburbs';
COMMENT ON COLUMN public.vacancy_rates.vacancy_rate IS 'Vacancy rate percentage (e.g., 2.5 = 2.5%)';
COMMENT ON COLUMN public.vacancy_rates.market_tightness IS 'tight: <1.5%, balanced: 1.5-3%, oversupplied: >3%';
