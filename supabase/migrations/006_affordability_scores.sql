-- Migration: Affordability scores table
-- Description: Rental affordability scores based on income-to-rent ratios
-- Dependencies: suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.affordability_scores (
    id BIGSERIAL PRIMARY KEY,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,
    record_date DATE NOT NULL,

    -- Income data (from ABS)
    median_household_income NUMERIC(12, 2) NOT NULL,  -- Annual household income
    income_per_capita NUMERIC(10, 2),
    income_quartile_1 NUMERIC(10, 2),  -- 25th percentile
    income_quartile_3 NUMERIC(10, 2),  -- 75th percentile

    -- Rent data
    median_weekly_rent NUMERIC(10, 2) NOT NULL,
    median_monthly_rent NUMERIC(10, 2),  -- Calculated as weekly * 52 / 12
    rent_quartile_1 NUMERIC(10, 2),
    rent_quartile_3 NUMERIC(10, 2),

    -- Affordability metrics
    affordability_ratio NUMERIC(5, 2) NOT NULL,  -- Rent as % of income
    affordability_score NUMERIC(3, 2) CHECK (affordability_score BETWEEN 0 AND 1),  -- 0=unaffordable, 1=very affordable
    affordability_category TEXT CHECK (affordability_category IN ('severely_unaffordable', 'unaffordable', 'moderate', 'affordable', 'very_affordable')),

    -- Income-to-rent ratios by household type
    single_ratio NUMERIC(5, 2),       -- Single person household
    couple_ratio NUMERIC(5, 2),       -- Couple without children
    family_ratio NUMERIC(5, 2),       -- Family with children

    -- Threshold indicators
    below_30_percent_income BOOLEAN,  -- Traditional affordability threshold
    below_25_percent_income BOOLEAN,
    below_20_percent_income BOOLEAN,

    -- Ranking
    affordability_rank INTEGER,       -- National ranking (1=most affordable)
    affordability_percentile NUMERIC(5, 2),  -- Percentile (0-100)

    -- Trend data
    affordability_change_1y NUMERIC(5, 2),  -- Change over 1 year (%)
    affordability_change_5y NUMERIC(5, 2),  -- Change over 5 years (%)

    -- Additional metrics
    rental_stress_percent NUMERIC(5, 2),  -- % of households in rental stress (>30% income)

    data_source TEXT DEFAULT 'abs',
    data_quality_score NUMERIC(3, 2) DEFAULT 1.00,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(suburb_id, record_date)
);

-- Create indexes for common queries
CREATE INDEX idx_affordability_suburb_id ON public.affordability_scores(suburb_id);
CREATE INDEX idx_affordability_record_date ON public.affordability_scores(record_date);
CREATE INDEX idx_affordability_suburb_date ON public.affordability_scores(suburb_id, record_date DESC);
CREATE INDEX idx_affordability_category ON public.affordability_scores(affordability_category);
CREATE INDEX idx_affordability_score ON public.affordability_scores(affordability_score);
CREATE INDEX idx_affordability_rank ON public.affordability_scores(affordability_rank);

-- Partial index for affordable suburbs (score > 0.7)
CREATE INDEX idx_affordability_affordable ON public.affordability_scores(suburb_id, affordability_score)
    WHERE affordability_score >= 0.7;

-- Partial index for severely unaffordable suburbs (score < 0.3)
CREATE INDEX idx_affordability_unaffordable ON public.affordability_scores(suburb_id, affordability_score)
    WHERE affordability_score <= 0.3;

-- Enable RLS
ALTER TABLE public.affordability_scores ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Authenticated users can view affordability scores"
    ON public.affordability_scores FOR SELECT
    TO authenticated
    USING (TRUE);

CREATE POLICY "Anonymous users can view affordability scores"
    ON public.affordability_scores FOR SELECT
    TO anon
    USING (TRUE);

CREATE POLICY "Service role has full access to affordability scores"
    ON public.affordability_scores FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_affordability_scores_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER affordability_scores_updated_at
    BEFORE UPDATE ON public.affordability_scores
    FOR EACH ROW
    EXECUTE FUNCTION update_affordability_scores_updated_at();

-- Function to auto-calculate affordability score
CREATE OR REPLACE FUNCTION public.calculate_affordability_score(p_ratio NUMERIC)
RETURNS NUMERIC AS $$
DECLARE
    v_score NUMERIC;
BEGIN
    -- Convert ratio (0-100) to score (0-1)
    -- <30% income = 1.0 (very affordable)
    -- 30-40% = 0.7 (affordable)
    -- 40-50% = 0.4 (moderate)
    -- 50-60% = 0.2 (unaffordable)
    -- >60% = 0.0 (severely unaffordable)
    IF p_ratio <= 20 THEN
        v_score := 1.0;
    ELSIF p_ratio <= 25 THEN
        v_score := 0.9;
    ELSIF p_ratio <= 30 THEN
        v_score := 0.75;
    ELSIF p_ratio <= 40 THEN
        v_score := 0.5;
    ELSIF p_ratio <= 50 THEN
        v_score := 0.3;
    ELSIF p_ratio <= 60 THEN
        v_score := 0.15;
    ELSE
        v_score := 0.0;
    END IF;
    RETURN v_score;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Function to classify affordability category
CREATE OR REPLACE FUNCTION public.classify_affordability(p_score NUMERIC)
RETURNS TEXT AS $$
BEGIN
    IF p_score >= 0.8 THEN
        RETURN 'very_affordable';
    ELSIF p_score >= 0.6 THEN
        RETURN 'affordable';
    ELSIF p_score >= 0.4 THEN
        RETURN 'moderate';
    ELSIF p_score >= 0.2 THEN
        RETURN 'unaffordable';
    ELSE
        RETURN 'severely_unaffordable';
    END IF;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Trigger to auto-calculate affordability metrics
CREATE OR REPLACE FUNCTION auto_calculate_affordability()
RETURNS TRIGGER AS $$
BEGIN
    -- Calculate monthly rent from weekly
    NEW.median_monthly_rent := (NEW.median_weekly_rent * 52 / 12);

    -- Calculate affordability ratio (rent as % of annual income)
    NEW.affordability_ratio := (NEW.median_monthly_rent * 12 / NULLIF(NEW.median_household_income, 0)) * 100;

    -- Calculate score and category
    NEW.affordability_score := public.calculate_affordability_score(NEW.affordability_ratio);
    NEW.affordability_category := public.classify_affordability(NEW.affordability_score);

    -- Set threshold flags
    NEW.below_30_percent_income := (NEW.affordability_ratio <= 30);
    NEW.below_25_percent_income := (NEW.affordability_ratio <= 25);
    NEW.below_20_percent_income := (NEW.affordability_ratio <= 20);

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER affordability_scores_auto_calculate
    BEFORE INSERT OR UPDATE OF median_weekly_rent, median_household_income ON public.affordability_scores
    FOR EACH ROW
    EXECUTE FUNCTION auto_calculate_affordability();

-- Function to get latest affordability for a suburb
CREATE OR REPLACE FUNCTION public.get_latest_affordability(
    p_suburb_id INTEGER
)
RETURNS TABLE (
    record_date DATE,
    affordability_ratio NUMERIC,
    affordability_score NUMERIC,
    affordability_category TEXT,
    median_weekly_rent NUMERIC,
    median_household_income NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        a.record_date,
        a.affordability_ratio,
        a.affordability_score,
        a.affordability_category,
        a.median_weekly_rent,
        a.median_household_income
    FROM public.affordability_scores a
    WHERE a.suburb_id = p_suburb_id
        AND a.record_date <= CURRENT_DATE
    ORDER BY a.record_date DESC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to search affordable suburbs
CREATE OR REPLACE FUNCTION public.search_affordable_suburbs(
    p_state TEXT DEFAULT NULL,
    p_min_score NUMERIC DEFAULT 0.6,
    p_max_rent NUMERIC DEFAULT NULL,
    p_limit INTEGER DEFAULT 20
)
RETURNS TABLE (
    suburb_id INTEGER,
    suburb_name TEXT,
    state TEXT,
    postcode TEXT,
    affordability_score NUMERIC,
    affordability_category TEXT,
    median_weekly_rent NUMERIC,
    affordability_ratio NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        s.id AS suburb_id,
        s.name AS suburb_name,
        s.state,
        s.postcode,
        a.affordability_score,
        a.affordability_category,
        a.median_weekly_rent,
        a.affordability_ratio
    FROM public.affordability_scores a
    JOIN public.suburbs s ON s.id = a.suburb_id
    WHERE a.record_date = (
        SELECT MAX(record_date) FROM public.affordability_scores
    )
        AND a.affordability_score >= p_min_score
        AND (p_state IS NULL OR s.state = p_state)
        AND (p_max_rent IS NULL OR a.median_weekly_rent <= p_max_rent)
        AND s.is_active = TRUE
    ORDER BY a.affordability_score DESC, a.median_weekly_rent ASC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.affordability_scores TO postgres, service_role;
GRANT SELECT ON public.affordability_scores TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.get_latest_affordability TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.search_affordable_suburbs TO anon, authenticated;

-- Comments
COMMENT ON TABLE public.affordability_scores IS 'Rental affordability scores by suburb based on income-to-rent ratios';
COMMENT ON COLUMN public.affordability_scores.affordability_ratio IS 'Rent as percentage of household income (lower is more affordable)';
COMMENT ON COLUMN public.affordability_scores.affordability_score IS '0-1 score where 1 is very affordable, 0 is severely unaffordable';
