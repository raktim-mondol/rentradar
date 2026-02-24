-- Migration: User profiles for extended user information
-- Created: 2024-01-01

CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    bio TEXT,
    company_name TEXT,
    abn TEXT,  -- Australian Business Number for agencies/landlords
    address TEXT,
    suburb_id INTEGER REFERENCES public.suburbs(id) ON DELETE SET NULL,
    website TEXT,
    linkedin_url TEXT,
    property_count INTEGER DEFAULT 0,  -- For landlords
    investment_portfolio_size INTEGER DEFAULT 0,  -- For investors
    agency_size TEXT,  -- For agencies: 'solo', 'small', 'medium', 'large'
    specialties TEXT[],  -- ['residential', 'commercial', 'property-management']
    license_number TEXT,  -- Real estate license
    notification_preferences JSONB DEFAULT '{
        "price_alerts": true,
        "vacancy_alerts": true,
        "market_updates": true,
        "yield_alerts": true
    }'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_profiles_suburb_id ON public.profiles(suburb_id);
CREATE INDEX idx_profiles_abn ON public.profiles(abn) WHERE abn IS NOT NULL;

-- Enable RLS
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own profile"
    ON public.profiles FOR SELECT
    USING (auth.uid() = id);

CREATE POLICY "Users can update own profile"
    ON public.profiles FOR UPDATE
    USING (auth.uid() = id)
    WITH CHECK (auth.uid() = id);

CREATE POLICY "Users can insert own profile"
    ON public.profiles FOR INSERT
    WITH CHECK (auth.uid() = id);

CREATE POLICY "Service role has full access to profiles"
    ON public.profiles FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_profiles_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION update_profiles_updated_at();

-- Grant permissions
GRANT ALL ON public.profiles TO postgres, service_role;
GRANT SELECT, INSERT, UPDATE ON public.profiles TO authenticated;
