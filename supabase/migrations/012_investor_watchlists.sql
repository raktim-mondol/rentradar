-- Migration: Investor watchlists table
-- Description: Suburbs that investors are tracking for yield and opportunities
-- Dependencies: users (001_users.sql), suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.investor_watchlists (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,

    -- Watchlist customization
    nickname TEXT,
    notes TEXT,

    -- Investment criteria for this suburb
    target_yield_pct NUMERIC(5, 2),  -- Minimum yield target (%)
    target_price_min NUMERIC(12, 2), -- Minimum property price
    target_price_max NUMERIC(12, 2), -- Maximum property price
    target_growth_pct NUMERIC(5, 2), -- Target annual growth (%)

    -- Alert preferences
    alert_on_yield_above BOOLEAN DEFAULT TRUE,
    alert_on_yield_below BOOLEAN DEFAULT FALSE,
    alert_on_price_drop BOOLEAN DEFAULT FALSE,
    alert_on_hotspot BOOLEAN DEFAULT TRUE,  -- When suburb becomes a hotspot

    -- Display settings
    is_favorite BOOLEAN DEFAULT FALSE,
    display_order INTEGER,

    -- Tracking
    last_viewed_at TIMESTAMP WITH TIME ZONE,
    view_count INTEGER DEFAULT 0,

    -- Snapshot of metrics when added
    initial_yield_pct NUMERIC(5, 2),
    initial_median_price NUMERIC(12, 2),
    initial_vacancy_rate NUMERIC(5, 2),

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- One entry per user per suburb
    UNIQUE(user_id, suburb_id)
);

-- Create indexes
CREATE INDEX idx_investor_watchlists_user_id ON public.investor_watchlists(user_id);
CREATE INDEX idx_investor_watchlists_suburb_id ON public.investor_watchlists(suburb_id);
CREATE INDEX idx_investor_watchlists_user_favorites ON public.investor_watchlists(user_id, is_favorite DESC)
    WHERE is_favorite = TRUE;
CREATE INDEX idx_investor_watchlists_user_order ON public.investor_watchlists(user_id, display_order);
CREATE INDEX idx_investor_watchlists_target_yield ON public.investor_watchlists(user_id, target_yield_pct);

-- Enable RLS
ALTER TABLE public.investor_watchlists ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own watchlist"
    ON public.investor_watchlists FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert to own watchlist"
    ON public.investor_watchlists FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own watchlist"
    ON public.investor_watchlists FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can delete from own watchlist"
    ON public.investor_watchlists FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);

CREATE POLICY "Service role has full access to investor_watchlists"
    ON public.investor_watchlists FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_investor_watchlists_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER investor_watchlists_updated_at
    BEFORE UPDATE ON public.investor_watchlists
    FOR EACH ROW
    EXECUTE FUNCTION update_investor_watchlists_updated_at();

-- Function to add suburb to watchlist
CREATE OR REPLACE FUNCTION public.add_to_watchlist(
    p_user_id UUID,
    p_suburb_id INTEGER,
    p_target_yield_pct NUMERIC DEFAULT NULL,
    p_nickname TEXT DEFAULT NULL
)
RETURNS BIGINT AS $$
DECLARE
    v_watchlist_id BIGINT;
    v_initial_yield NUMERIC;
BEGIN
    -- Get current yield for suburb
    SELECT y.gross_yield_pct INTO v_initial_yield
    FROM public.yields y
    WHERE y.suburb_id = p_suburb_id
    ORDER BY y.record_date DESC
    LIMIT 1;

    INSERT INTO public.investor_watchlists (
        user_id,
        suburb_id,
        target_yield_pct,
        nickname,
        initial_yield_pct
    )
    VALUES (
        p_user_id,
        p_suburb_id,
        p_target_yield_pct,
        p_nickname,
        v_initial_yield
    )
    ON CONFLICT (user_id, suburb_id) DO NOTHING
    RETURNING id INTO v_watchlist_id;

    RETURN v_watchlist_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get user's watchlist with current metrics
CREATE OR REPLACE FUNCTION public.get_investor_watchlist(
    p_user_id UUID
)
RETURNS TABLE (
    watchlist_id BIGINT,
    suburb_id INTEGER,
    suburb_name TEXT,
    state TEXT,
    postcode TEXT,
    nickname TEXT,
    target_yield_pct NUMERIC,
    current_yield_pct NUMERIC,
    yield_change NUMERIC,
    median_price NUMERIC,
    vacancy_rate NUMERIC,
    capital_growth_1y NUMERIC,
    is_hotspot BOOLEAN,
    is_favorite BOOLEAN,
    added_at TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        iw.id AS watchlist_id,
        s.id AS suburb_id,
        s.name AS suburb_name,
        s.state,
        s.postcode,
        iw.nickname,
        iw.target_yield_pct,
        y.gross_yield_pct AS current_yield_pct,
        y.yield_change_1y AS yield_change,
        y.median_price,
        vr.vacancy_rate,
        y.capital_growth_1y,
        y.is_hotspot,
        iw.is_favorite,
        iw.created_at AS added_at
    FROM public.investor_watchlists iw
    JOIN public.suburbs s ON s.id = iw.suburb_id
    LEFT JOIN LATERAL (
        SELECT
            gross_yield_pct,
            yield_change_1y,
            median_price,
            capital_growth_1y,
            is_hotspot
        FROM public.yields
        WHERE suburb_id = iw.suburb_id
        ORDER BY record_date DESC
        LIMIT 1
    ) y ON TRUE
    LEFT JOIN LATERAL (
        SELECT vacancy_rate
        FROM public.vacancy_rates
        WHERE suburb_id = iw.suburb_id
        ORDER BY record_date DESC
        LIMIT 1
    ) vr ON TRUE
    WHERE iw.user_id = p_user_id
        AND s.is_active = TRUE
    ORDER BY iw.is_favorite DESC, iw.display_order, iw.created_at;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to remove from watchlist
CREATE OR REPLACE FUNCTION public.remove_from_watchlist(
    p_user_id UUID,
    p_suburb_id INTEGER
)
RETURNS BOOLEAN AS $$
BEGIN
    DELETE FROM public.investor_watchlists
    WHERE user_id = p_user_id AND suburb_id = p_suburb_id;
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.investor_watchlists TO postgres, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.investor_watchlists TO authenticated;
GRANT EXECUTE ON FUNCTION public.add_to_watchlist TO authenticated;
GRANT EXECUTE ON FUNCTION public.get_investor_watchlist TO authenticated;
GRANT EXECUTE ON FUNCTION public.remove_from_watchlist TO authenticated;

-- Comments
COMMENT ON TABLE public.investor_watchlists IS 'Suburbs that investors are tracking for yield and opportunities';
COMMENT ON COLUMN public.investor_watchlists.target_yield_pct IS 'Minimum yield threshold investor is looking for';
