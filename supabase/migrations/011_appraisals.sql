-- Migration: Appraisals table (calculated rent appraisals)
-- Description: Stored rent appraisal results for properties
-- Dependencies: properties (010_properties.sql)

CREATE TABLE IF NOT EXISTS public.appraisals (
    id BIGSERIAL PRIMARY KEY,
    property_id BIGINT NOT NULL REFERENCES public.properties(id) ON DELETE CASCADE,
    suburb_id INTEGER NOT NULL,  -- Denormalized for quick queries

    -- Request details
    requested_by UUID NOT NULL REFERENCES public.users(id),
    requested_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Property summary (snapshot at time of appraisal)
    property_type TEXT NOT NULL,
    bedrooms INTEGER NOT NULL,
    bathrooms INTEGER NOT NULL,
    car_spaces INTEGER,
    building_area_sqm NUMERIC(8, 2),
    year_built INTEGER,
    condition_rating TEXT,

    -- Appraisal results (weekly rent)
    estimated_rent_low NUMERIC(10, 2) NOT NULL,      -- Low estimate (10th percentile)
    estimated_rent_median NUMERIC(10, 2) NOT NULL,   -- Median estimate (50th percentile)
    estimated_rent_high NUMERIC(10, 2) NOT NULL,     -- High estimate (90th percentile)
    estimated_rent_range NUMERIC(10, 2),             -- Difference between high and low

    -- Confidence metrics
    confidence_score NUMERIC(3, 2) CHECK (confidence_score BETWEEN 0 AND 1),
    confidence_level TEXT CHECK (confidence_level IN ('low', 'medium', 'high')),

    -- Comparable properties
    comparable_count INTEGER DEFAULT 0,
    comparable_ids INTEGER[],  -- IDs of comparable properties
    comparable_rent_avg NUMERIC(10, 2),
    comparable_rent_median NUMERIC(10, 2),

    -- Adjustments
    adjustment_condition NUMERIC(5, 2),    -- Adjustment % for condition
    adjustment_location NUMERIC(5, 2),     -- Adjustment % for location
    adjustment_features NUMERIC(5, 2),     -- Adjustment % for features
    adjustment_total NUMERIC(5, 2),        -- Total adjustment %

    -- Market context
    market_rent_low NUMERIC(10, 2),        -- Market range for similar properties
    market_rent_high NUMERIC(10, 2),
    market_rent_avg NUMERIC(10, 2),
    vacancy_rate NUMERIC(5, 2),            -- Current vacancy rate for area
    days_on_market_avg NUMERIC(5, 1),      -- Average days to rent

    -- Yield information (for investors)
    estimated_annual_rent NUMERIC(12, 2),
    estimated_yield_pct NUMERIC(5, 2),     -- If property value known

    -- AI/Model info
    model_version TEXT,
    calculation_method TEXT DEFAULT 'comparable_plus_ai',  -- 'comparable', 'ai', 'comparable_plus_ai'
    metadata JSONB DEFAULT '{}'::jsonb,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Ensure we track history (don't limit one appraisal per property)
    -- User can request multiple appraisals over time
);

-- Create indexes
CREATE INDEX idx_appraisals_property_id ON public.appraisals(property_id);
CREATE INDEX idx_appraisals_suburb_id ON public.appraisals(suburb_id);
CREATE INDEX idx_appraisals_requested_by ON public.appraisals(requested_by);
CREATE INDEX idx_appraisals_requested_at ON public.appraisals(requested_at DESC);
CREATE INDEX idx_appraisals_property_type ON public.appraisals(property_type, bedrooms);

-- Composite index for latest appraisals
CREATE INDEX idx_appraisals_latest ON public.appraisals(property_id, requested_at DESC);

-- Enable RLS
ALTER TABLE public.appraisals ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own appraisals"
    ON public.appraisals FOR SELECT
    TO authenticated
    USING (requested_by = auth.uid());

CREATE POLICY "Service role has full access to appraisals"
    ON public.appraisals FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_appraisals_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER appraisals_updated_at
    BEFORE UPDATE ON public.appraisals
    FOR EACH ROW
    EXECUTE FUNCTION update_appraisals_updated_at();

-- Function to create an appraisal
CREATE OR REPLACE FUNCTION public.create_appraisal(
    p_property_id BIGINT,
    p_requested_by UUID,
    p_estimated_low NUMERIC,
    p_estimated_median NUMERIC,
    p_estimated_high NUMERIC,
    p_confidence_score NUMERIC,
    p_comparable_ids INTEGER[] DEFAULT NULL,
    p_model_version TEXT DEFAULT 'v1.0'
)
RETURNS BIGINT AS $$
DECLARE
    v_appraisal_id BIGINT;
    v_property RECORD;
    v_suburb_id INTEGER;
BEGIN
    -- Get property details
    SELECT p.*, s.id as suburb_id
    INTO v_property
    FROM public.properties p
    JOIN public.suburbs s ON s.id = p.suburb_id
    WHERE p.id = p_property_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Property not found: %', p_property_id;
    END IF;

    v_suburb_id := v_property.suburb_id;

    -- Insert appraisal
    INSERT INTO public.appraisals (
        property_id,
        suburb_id,
        requested_by,
        property_type,
        bedrooms,
        bathrooms,
        car_spaces,
        building_area_sqm,
        year_built,
        condition_rating,
        estimated_rent_low,
        estimated_rent_median,
        estimated_rent_high,
        estimated_rent_range,
        confidence_score,
        confidence_level,
        comparable_count,
        comparable_ids,
        model_version,
        estimated_annual_rent
    )
    VALUES (
        p_property_id,
        v_suburb_id,
        p_requested_by,
        v_property.property_type,
        v_property.bedrooms,
        v_property.bathrooms,
        v_property.car_spaces,
        v_property.building_area_sqm,
        v_property.year_built,
        v_property.condition_rating,
        p_estimated_low,
        p_estimated_median,
        p_estimated_high,
        p_estimated_high - p_estimated_low,
        p_confidence_score,
        CASE
            WHEN p_confidence_score >= 0.7 THEN 'high'
            WHEN p_confidence_score >= 0.4 THEN 'medium'
            ELSE 'low'
        END,
        COALESCE(array_length(p_comparable_ids, 1), 0),
        p_comparable_ids,
        p_model_version,
        p_estimated_median * 52
    )
    RETURNING id INTO v_appraisal_id;

    RETURN v_appraisal_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get latest appraisal for a property
CREATE OR REPLACE FUNCTION public.get_latest_appraisal(
    p_property_id BIGINT
)
RETURNS TABLE (
    appraisal_id BIGINT,
    estimated_rent_low NUMERIC,
    estimated_rent_median NUMERIC,
    estimated_rent_high NUMERIC,
    confidence_score NUMERIC,
    requested_at TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        a.id AS appraisal_id,
        a.estimated_rent_low,
        a.estimated_rent_median,
        a.estimated_rent_high,
        a.confidence_score,
        a.requested_at
    FROM public.appraisals a
    WHERE a.property_id = p_property_id
    ORDER BY a.requested_at DESC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.appraisals TO postgres, service_role;
GRANT SELECT ON public.appraisals TO authenticated;
GRANT EXECUTE ON FUNCTION public.create_appraisal TO service_role;
GRANT EXECUTE ON FUNCTION public.get_latest_appraisal TO authenticated;

-- Comments
COMMENT ON TABLE public.appraisals IS 'Calculated rent appraisals with low/median/high estimates';
COMMENT ON COLUMN public.appraisals.confidence_score IS '0-1 score indicating reliability of the appraisal estimate';
COMMENT ON COLUMN public.appraisals.estimated_rent_median IS 'The most likely weekly rent (50th percentile)';
