-- Migration: Yields table (investor metrics)
-- Description: Yield metrics, capital growth, and days-on-market for investors
-- Dependencies: suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.yields (
    id BIGSERIAL PRIMARY KEY,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,
    record_date DATE NOT NULL,

    -- Property prices (median values)
    median_house_price NUMERIC(12, 2),
    median_unit_price NUMERIC(12, 2),
    median_price NUMERIC(12, 2),  -- Overall median

    -- Rental yields (annual rent / property price * 100)
    gross_yield_pct NUMERIC(5, 2),      -- Overall gross yield
    house_yield_pct NUMERIC(5, 2),      -- House yield
    unit_yield_pct NUMERIC(5, 2),       -- Unit yield

    -- Yield trends
    yield_change_1y NUMERIC(5, 2),      -- Yield change over 1 year (%)
    yield_change_5y NUMERIC(5, 2),      -- Yield change over 5 years (%)
    yield_trend TEXT CHECK (yield_trend IN ('increasing', 'stable', 'decreasing')),

    -- Days on Market
    days_on_market NUMERIC(5, 1),       -- Average days to rent property
    days_on_market_change NUMERIC(5, 2),-- Change from previous period (%)
    days_on_market_house NUMERIC(5, 1),
    days_on_market_unit NUMERIC(5, 1),

    -- Capital growth
    capital_growth_1y NUMERIC(5, 2),    -- Price growth over 1 year (%)
    capital_growth_3y NUMERIC(5, 2),    -- Price growth over 3 years (%)
    capital_growth_5y NUMERIC(5, 2),    -- Price growth over 5 years (%)
    capital_growth_10y NUMERIC(5, 2),   -- Price growth over 10 years (%)

    -- Rental demand metrics
    rental_demand_score NUMERIC(3, 2) CHECK (rental_demand_score BETWEEN 0 AND 1),
    rental_growth_1y NUMERIC(5, 2),     -- Rent change over 1 year (%)
    rental_growth_5y NUMERIC(5, 2),     -- Rent change over 5 years (%)

    -- Investor rankings
    yield_rank INTEGER,                 -- National ranking by yield
    yield_percentile NUMERIC(5, 2),     -- Percentile (0-100)
    growth_rank INTEGER,                -- National ranking by growth
    growth_percentile NUMERIC(5, 2),

    -- Hotspot indicator
    is_hotspot BOOLEAN DEFAULT FALSE,   -- High yield + growth area
    hotspot_reason TEXT,                -- e.g., 'High yield and capital growth'
    hotspot_score NUMERIC(5, 2),        -- Combined score (0-100)

    -- Vacancy correlation
    vacancy_rate NUMERIC(5, 2),         -- Current vacancy rate
    vacancy_trend TEXT,                 -- 'tightening', 'stable', 'loosening'

    -- Risk indicators
    investment_risk_score NUMERIC(3, 2) CHECK (investment_risk_score BETWEEN 0 AND 1),
    risk_rating TEXT CHECK (risk_rating IN ('low', 'medium', 'high')),

    -- Additional metrics
    rental_vacancy_days INTEGER,        -- Average days properties stay vacant
    landlord_market BOOLEAN,            -- TRUE = landlord's market (low vacancy)
    tenant_market BOOLEAN,              -- TRUE = tenant's market (high vacancy)

    data_source TEXT DEFAULT 'corelogic',
    data_quality_score NUMERIC(3, 2) DEFAULT 1.00,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(suburb_id, record_date)
);

-- Create indexes
CREATE INDEX idx_yields_suburb_id ON public.yields(suburb_id);
CREATE INDEX idx_yields_record_date ON public.yields(record_date);
CREATE INDEX idx_yields_suburb_date ON public.yields(suburb_id, record_date DESC);
CREATE INDEX idx_yields_gross_yield ON public.yields(gross_yield_pct DESC);
CREATE INDEX idx_yields_is_hotspot ON public.yields(is_hotspot) WHERE is_hotspot = TRUE;
CREATE INDEX idx_yields_yield_rank ON public.yields(yield_rank);
CREATE INDEX idx_yields_growth_rank ON public.yields(growth_rank);

-- Partial index for high yield suburbs (>5%)
CREATE INDEX idx_yields_high_yield ON public.yields(suburb_id, gross_yield_pct)
    WHERE gross_yield_pct >= 5.0;

-- Partial index for recent records
CREATE INDEX idx_yields_recent ON public.yields(suburb_id, record_date)
    WHERE record_date >= (CURRENT_DATE - INTERVAL '1 year');

-- Composite index for hotspot queries
CREATE INDEX idx_yields_hotspot_query ON public.yields(suburb_id, is_hotspot, hotspot_score DESC)
    WHERE is_hotspot = TRUE;

-- Enable RLS
ALTER TABLE public.yields ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Authenticated users can view yields"
    ON public.yields FOR SELECT
    TO authenticated
    USING (TRUE);

CREATE POLICY "Anonymous users can view yields"
    ON public.yields FOR SELECT
    TO anon
    USING (TRUE);

CREATE POLICY "Service role has full access to yields"
    ON public.yields FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_yields_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER yields_updated_at
    BEFORE UPDATE ON public.yields
    FOR EACH ROW
    EXECUTE FUNCTION update_yields_updated_at();

-- Function to auto-calculate hotspot status
CREATE OR REPLACE FUNCTION public.calculate_hotspot_status(
    p_yield_pct NUMERIC,
    p_capital_growth NUMERIC,
    p_vacancy_rate NUMERIC
)
RETURNS TABLE (
    is_hotspot BOOLEAN,
    hotspot_score NUMERIC,
    hotspot_reason TEXT
) AS $$
DECLARE
    v_score NUMERIC;
    v_reason TEXT := '';
    v_hotspot BOOLEAN := FALSE;
BEGIN
    -- Calculate hotspot score (0-100)
    -- High yield (>5%), good growth (>5%), low vacancy (<3%)
    v_score :=
        LEAST(40, p_yield_pct * 6) +  -- Max 40 points for yield (e.g., 6.5%+ = 40)
        CASE
            WHEN p_capital_growth >= 10 THEN 30
            WHEN p_capital_growth >= 5 THEN 20
            WHEN p_capital_growth >= 2 THEN 10
            ELSE 0
        END +
        CASE
            WHEN p_vacancy_rate <= 2 THEN 30
            WHEN p_vacancy_rate <= 3 THEN 20
            WHEN p_vacancy_rate <= 4 THEN 10
            ELSE 0
        END;

    -- Determine hotspot reasons
    IF p_yield_pct >= 5 THEN
        v_reason := v_reason || ',High yield';
    END IF;
    IF p_capital_growth >= 5 THEN
        v_reason := v_reason || ',Strong growth';
    END IF;
    IF p_vacancy_rate <= 3 THEN
        v_reason := v_reason || ',Tight market';
    END IF;

    -- Trim leading comma
    IF v_reason != '' THEN
        v_reason := substring(v_reason FROM 2);
    END IF;

    v_hotspot := (v_score >= 50);

    RETURN QUERY SELECT v_hotspot, v_score, v_reason;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-calculate hotspot
CREATE OR REPLACE FUNCTION auto_calculate_yield_hotspot()
RETURNS TRIGGER AS $$
BEGIN
    -- Calculate hotspot status
    SELECT is_hotspot, hotspot_score, hotspot_reason
    INTO NEW.is_hotspot, NEW.hotspot_score, NEW.hotspot_reason
    FROM public.calculate_hotspot_status(
        COALESCE(NEW.gross_yield_pct, 0),
        COALESCE(NEW.capital_growth_1y, 0),
        COALESCE(NEW.vacancy_rate, 5)
    );

    -- Determine market type
    NEW.landlord_market := (NEW.vacancy_rate < 2.5);
    NEW.tenant_market := (NEW.vacancy_rate > 3.5);

    -- Determine risk rating
    NEW.risk_rating := CASE
        WHEN NEW.investment_risk_score >= 0.7 THEN 'high'
        WHEN NEW.investment_risk_score >= 0.4 THEN 'medium'
        ELSE 'low'
    END;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER yields_auto_calculate
    BEFORE INSERT OR UPDATE OF gross_yield_pct, capital_growth_1y, vacancy_rate ON public.yields
    FOR EACH ROW
    EXECUTE FUNCTION auto_calculate_yield_hotspot();

-- Function to get latest yield for a suburb
CREATE OR REPLACE FUNCTION public.get_latest_yield(
    p_suburb_id INTEGER
)
RETURNS TABLE (
    record_date DATE,
    gross_yield_pct NUMERIC,
    capital_growth_1y NUMERIC,
    days_on_market NUMERIC,
    vacancy_rate NUMERIC,
    is_hotspot BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        y.record_date,
        y.gross_yield_pct,
        y.capital_growth_1y,
        y.days_on_market,
        y.vacancy_rate,
        y.is_hotspot
    FROM public.yields y
    WHERE y.suburb_id = p_suburb_id
        AND y.record_date <= CURRENT_DATE
    ORDER BY y.record_date DESC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to search high-yield suburbs
CREATE OR REPLACE FUNCTION public.search_high_yield_suburbs(
    p_min_yield NUMERIC DEFAULT 5.0,
    p_state TEXT DEFAULT NULL,
    p_limit INTEGER DEFAULT 20
)
RETURNS TABLE (
    suburb_id INTEGER,
    suburb_name TEXT,
    state TEXT,
    postcode TEXT,
    gross_yield_pct NUMERIC,
    capital_growth_1y NUMERIC,
    vacancy_rate NUMERIC,
    is_hotspot BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        s.id AS suburb_id,
        s.name AS suburb_name,
        s.state,
        s.postcode,
        y.gross_yield_pct,
        y.capital_growth_1y,
        y.vacancy_rate,
        y.is_hotspot
    FROM public.yields y
    JOIN public.suburbs s ON s.id = y.suburb_id
    WHERE y.record_date = (
        SELECT MAX(record_date) FROM public.yields
    )
        AND y.gross_yield_pct >= p_min_yield
        AND (p_state IS NULL OR s.state = p_state)
        AND s.is_active = TRUE
    ORDER BY y.gross_yield_pct DESC, y.capital_growth_1y DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.yields TO postgres, service_role;
GRANT SELECT ON public.yields TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_latest_yield TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.search_high_yield_suburbs TO authenticated;

-- Comments
COMMENT ON TABLE public.yields IS 'Investment metrics: rental yields, capital growth, days-on-market';
COMMENT ON COLUMN public.yields.gross_yield_pct IS 'Annual rental yield percentage (annual rent / property price * 100)';
COMMENT ON COLUMN public.yields.is_hotspot IS 'Areas with high yield + growth + low vacancy (score >= 50)';
