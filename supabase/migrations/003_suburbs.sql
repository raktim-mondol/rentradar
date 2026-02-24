-- Migration: Suburbs table for Australian suburb data
-- Description: Master list of suburbs with ABS codes and boundaries
-- Dependencies: None

-- Enable PostGIS for geospatial queries
CREATE EXTENSION IF NOT EXISTS "postgis";

CREATE TABLE IF NOT EXISTS public.suburbs (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('NSW', 'VIC', 'QLD', 'WA', 'SA', 'TAS', 'NT', 'ACT')),
    postcode TEXT,
    abs_code TEXT UNIQUE NOT NULL,  -- Australian Bureau of Statistics code
    gccsa_code TEXT,  -- Greater Capital City Statistical Area
    sa4_code TEXT,    -- Statistical Area Level 4
    sa3_code TEXT,    -- Statistical Area Level 3
    sa2_code TEXT,    -- Statistical Area Level 2
    boundary_geojson JSONB,  -- Suburb boundary polygon for Mapbox
    center_lat NUMERIC(10, 8),  -- Center latitude for map zoom
    center_lng NUMERIC(11, 8),  -- Center longitude for map zoom
    population INTEGER,
    median_age NUMERIC(4, 1),
    median_household_income NUMERIC(12, 2),
    total_dwellings INTEGER,
    area_sqkm NUMERIC(10, 2),
    region_name TEXT,  -- e.g., 'Sydney Inner City', 'Melbourne East'
    property_types TEXT[] DEFAULT ARRAY['house', 'unit', 'townhouse'],  -- Available property types
    data_source TEXT DEFAULT 'abs',  -- Source of suburb data
    data_quality_score NUMERIC(3, 2) DEFAULT 1.00,  -- Quality of data (0-1)
    is_active BOOLEAN DEFAULT TRUE,  -- Hide deprecated suburb records
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for common queries
CREATE INDEX idx_suburbs_name ON public.suburbs(name);
CREATE INDEX idx_suburbs_state ON public.suburbs(state);
CREATE INDEX idx_suburbs_postcode ON public.suburbs(postcode);
CREATE INDEX idx_suburbs_abs_code ON public.suburbs(abs_code);
CREATE INDEX idx_suburbs_gccsa_code ON public.suburbs(gccsa_code);
CREATE INDEX idx_suburbs_region_name ON public.suburbs(region_name);
CREATE INDEX idx_suburbs_is_active ON public.suburbs(is_active) WHERE is_active = TRUE;

-- GIN index for GeoJSON queries
CREATE INDEX idx_suburbs_boundary_geojson ON public.suburbs USING GIN (boundary_geojson);

-- Composite index for state + name searches
CREATE INDEX idx_suburbs_state_name ON public.suburbs(state, name);

-- PostGIS spatial index if boundary_geojson is converted to geometry
-- CREATE INDEX idx_suburbs_boundary_geom ON public.suburbs USING GIST (boundary_geom);

-- Enable RLS (public read access for authenticated users)
ALTER TABLE public.suburbs ENABLE ROW LEVEL SECURITY;

-- RLS Policies
-- All authenticated users can view suburbs
CREATE POLICY "Authenticated users can view suburbs"
    ON public.suburbs FOR SELECT
    TO authenticated
    USING (is_active = TRUE);

-- Anonymous users can view suburbs (for public listings)
CREATE POLICY "Anonymous users can view suburbs"
    ON public.suburbs FOR SELECT
    TO anon
    USING (is_active = TRUE);

-- Service role can do everything
CREATE POLICY "Service role has full access to suburbs"
    ON public.suburbs FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger function (reusing or creating)
CREATE OR REPLACE FUNCTION update_suburbs_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER suburbs_updated_at
    BEFORE UPDATE ON public.suburbs
    FOR EACH ROW
    EXECUTE FUNCTION update_suburbs_updated_at();

-- Function to search suburbs with partial matching
CREATE OR REPLACE FUNCTION public.search_suburbs(
    search_term TEXT DEFAULT '',
    state_filter TEXT DEFAULT NULL,
    limit_count INTEGER DEFAULT 20
)
RETURNS TABLE (
    id INTEGER,
    name TEXT,
    state TEXT,
    postcode TEXT,
    full_name TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        s.id,
        s.name,
        s.state,
        s.postcode,
        s.name || ', ' || s.state || ' ' || COALESCE(s.postcode, '') as full_name
    FROM public.suburbs s
    WHERE s.is_active = TRUE
        AND (state_filter IS NULL OR s.state = state_filter)
        AND (search_term = '' OR
             s.name ILIKE '%' || search_term || '%' OR
             s.postcode ILIKE '%' || search_term || '%')
    ORDER BY
        CASE WHEN s.name ILIKE search_term || '%' THEN 0 ELSE 1 END,
        s.name
    LIMIT limit_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT USAGE ON SCHEMA public TO postgres, anon, authenticated, service_role;
GRANT ALL ON public.suburbs TO postgres, service_role;
GRANT SELECT ON public.suburbs TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.search_suburbs TO anon, authenticated;

-- Add comment for documentation
COMMENT ON TABLE public.suburbs IS 'Master list of Australian suburbs with ABS codes and boundary data';
COMMENT ON COLUMN public.suburbs.abs_code IS 'Australian Bureau of Statistics unique identifier';
COMMENT ON COLUMN public.suburbs.boundary_geojson IS 'GeoJSON polygon for Mapbox choropleth maps';
