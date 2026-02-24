-- Migration: Properties table (for landlord appraisals)
-- Description: Property inputs for rent appraisals
-- Dependencies: users (001_users.sql), suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.properties (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES public.users(id) ON DELETE SET NULL,  -- NULL for agency-owned properties
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,

    -- Property address
    address_line1 TEXT,
    address_line2 TEXT,
    postcode TEXT,
    state TEXT,

    -- Property details
    property_type TEXT NOT NULL CHECK (property_type IN ('house', 'unit', 'townhouse', 'studio', 'apartment', 'villa', 'terrace')),
    bedrooms INTEGER NOT NULL CHECK (bedrooms BETWEEN 0 AND 10),
    bathrooms INTEGER NOT NULL CHECK (bathrooms BETWEEN 1 AND 5),
    car_spaces INTEGER CHECK (car_spaces BETWEEN 0 AND 5),

    -- Size and land
    building_area_sqm NUMERIC(8, 2),
    land_area_sqm NUMERIC(10, 2),
    floor_level INTEGER,  -- For units/apartments
    total_floors INTEGER,  -- Total floors in building

    -- Age and condition
    year_built INTEGER CHECK (year_built BETWEEN 1800 AND EXTRACT(YEAR FROM CURRENT_DATE) + 1),
    condition_rating TEXT CHECK (condition_rating IN ('excellent', 'good', 'fair', 'poor', 'needs_work')),
    renovation_level TEXT CHECK (renovation_level IN ('none', 'minor', 'modern', 'luxury')),

    -- Features
    has_pool BOOLEAN DEFAULT FALSE,
    has_garden BOOLEAN DEFAULT FALSE,
    has_aircon BOOLEAN DEFAULT FALSE,
    has_heating BOOLEAN DEFAULT FALSE,
    has_secure_parking BOOLEAN DEFAULT FALSE,
    has_balcony BOOLEAN DEFAULT FALSE,
    has_ensuite BOOLEAN DEFAULT FALSE,
    is_furnished BOOLEAN DEFAULT FALSE,
    is_pet_friendly BOOLEAN DEFAULT FALSE,

    -- Additional features (JSONB for flexibility)
    additional_features JSONB DEFAULT '{
        "dishwasher": false,
        "laundry": false,
        "storage": false,
        "gym": false,
        "intercom": false
    }'::jsonb,

    -- Property access
    property_name TEXT,  -- User-friendly name like "My Investment Property"
    is_agent_managed BOOLEAN DEFAULT FALSE,
    agency_id UUID,  -- Reference to agency user

    -- Status
    status TEXT DEFAULT 'active' CHECK (status IN ('draft', 'active', 'rented', 'withdrawn', 'archived')),
    listed_date DATE,
    rented_date DATE,

    -- For rented properties
    current_rent NUMERIC(10, 2),
    lease_expiry DATE,

    -- Source metadata
    data_source TEXT DEFAULT 'manual',  -- 'manual', 'imported', 'api'
    external_property_id TEXT,  -- ID from external source

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_properties_user_id ON public.properties(user_id) WHERE user_id IS NOT NULL;
CREATE INDEX idx_properties_suburb_id ON public.properties(suburb_id);
CREATE INDEX idx_properties_status ON public.properties(status);
CREATE INDEX idx_properties_property_type ON public.properties(property_type);
CREATE INDEX idx_properties_bedrooms ON public.properties(bedrooms);
CREATE INDEX idx_properties_agency_id ON public.properties(agency_id) WHERE agency_id IS NOT NULL;

-- Composite index for appraisal searches
CREATE INDEX idx_properties_appraisal ON public.properties(suburb_id, property_type, bedrooms, status)
    WHERE status IN ('active', 'rented');

-- Enable RLS
ALTER TABLE public.properties ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own properties"
    ON public.properties FOR SELECT
    TO authenticated
    USING (
        auth.uid() = user_id OR
        auth.uid() = agency_id OR
        (SELECT role FROM public.users WHERE id = auth.uid()) = 'admin'
    );

CREATE POLICY "Users can insert own properties"
    ON public.properties FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id OR auth.uid() = agency_id);

CREATE POLICY "Users can update own properties"
    ON public.properties FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id OR auth.uid() = agency_id)
    WITH CHECK (auth.uid() = user_id OR auth.uid() = agency_id);

CREATE POLICY "Users can delete own properties"
    ON public.properties FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR auth.uid() = agency_id);

CREATE POLICY "Service role has full access to properties"
    ON public.properties FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_properties_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER properties_updated_at
    BEFORE UPDATE ON public.properties
    FOR EACH ROW
    EXECUTE FUNCTION update_properties_updated_at();

-- Function to create a property for appraisal
CREATE OR REPLACE FUNCTION public.create_property_for_appraisal(
    p_user_id UUID,
    p_suburb_id INTEGER,
    p_property_type TEXT,
    p_bedrooms INTEGER,
    p_bathrooms INTEGER
)
RETURNS BIGINT AS $$
DECLARE
    v_property_id BIGINT;
BEGIN
    INSERT INTO public.properties (
        user_id,
        suburb_id,
        property_type,
        bedrooms,
        bathrooms,
        status
    )
    VALUES (
        p_user_id,
        p_suburb_id,
        p_property_type,
        p_bedrooms,
        p_bathrooms,
        'active'
    )
    RETURNING id INTO v_property_id;

    RETURN v_property_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to find comparable properties
CREATE OR REPLACE FUNCTION public.find_comparable_properties(
    p_suburb_id INTEGER,
    p_property_type TEXT,
    p_bedrooms INTEGER,
    p_bathrooms INTEGER,
    p_limit INTEGER DEFAULT 10
)
RETURNS TABLE (
    property_id BIGINT,
    suburb_name TEXT,
    property_type TEXT,
    bedrooms INTEGER,
    bathrooms INTEGER,
    current_rent NUMERIC,
    building_area_sqm NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        p.id AS property_id,
        s.name AS suburb_name,
        p.property_type,
        p.bedrooms,
        p.bathrooms,
        p.current_rent,
        p.building_area_sqm
    FROM public.properties p
    JOIN public.suburbs s ON s.id = p.suburb_id
    WHERE p.suburb_id = p_suburb_id
        AND p.property_type = p_property_type
        AND p.bedrooms = p_bedrooms
        AND p.bathrooms = p_bathrooms
        AND p.status IN ('active', 'rented')
        AND p.current_rent IS NOT NULL
    ORDER BY p.updated_at DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.properties TO postgres, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.properties TO authenticated;
GRANT EXECUTE ON FUNCTION public.create_property_for_appraisal TO authenticated;
GRANT EXECUTE ON FUNCTION public.find_comparable_properties TO authenticated, service_role;

-- Comments
COMMENT ON TABLE public.properties IS 'Property details for landlord appraisals and portfolio management';
COMMENT ON COLUMN public.properties.condition_rating IS 'Overall condition: excellent, good, fair, poor, needs_work';
