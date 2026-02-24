-- Migration: Saved suburbs table
-- Description: Users can save/bookmark suburbs for quick access
-- Dependencies: users (001_users.sql), suburbs (003_suburbs.sql)

CREATE TABLE IF NOT EXISTS public.saved_suburbs (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    suburb_id INTEGER NOT NULL REFERENCES public.suburbs(id) ON DELETE CASCADE,

    -- User customization for their saved suburb
    nickname TEXT,  -- Custom name like "Home", "Work area", etc.
    notes TEXT,     -- User notes about this suburb

    -- Alert preferences for this saved suburb
    alert_on_rent_change BOOLEAN DEFAULT TRUE,
    alert_on_vacancy_change BOOLEAN DEFAULT TRUE,
    alert_on_affordability_change BOOLEAN DEFAULT FALSE,
    min_price_alert NUMERIC(10, 2),     -- Alert if rent below this
    max_price_alert NUMERIC(10, 2),     -- Alert if rent above this
    min_vacancy_alert NUMERIC(5, 2),    -- Alert if vacancy below this (%)

    -- Display preferences
    is_favorite BOOLEAN DEFAULT FALSE,  -- Mark as favorite for quick access
    display_order INTEGER,              -- Custom sort order

    -- Tracking
    last_viewed_at TIMESTAMP WITH TIME ZONE,
    view_count INTEGER DEFAULT 0,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- One entry per user per suburb
    UNIQUE(user_id, suburb_id)
);

-- Create indexes
CREATE INDEX idx_saved_suburbs_user_id ON public.saved_suburbs(user_id);
CREATE INDEX idx_saved_suburbs_suburb_id ON public.saved_suburbs(suburb_id);
CREATE INDEX idx_saved_suburbs_user_favorites ON public.saved_suburbs(user_id, is_favorite DESC, display_order)
    WHERE is_favorite = TRUE;
CREATE INDEX idx_saved_suburbs_user_order ON public.saved_suburbs(user_id, display_order);
CREATE INDEX idx_saved_suburbs_last_viewed ON public.saved_suburbs(user_id, last_viewed_at DESC);

-- Enable RLS
ALTER TABLE public.saved_suburbs ENABLE ROW LEVEL SECURITY;

-- RLS Policies
-- Users can view their own saved suburbs
CREATE POLICY "Users can view own saved suburbs"
    ON public.saved_suburbs FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- Users can insert their own saved suburbs
CREATE POLICY "Users can insert own saved suburbs"
    ON public.saved_suburbs FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

-- Users can update their own saved suburbs
CREATE POLICY "Users can update own saved suburbs"
    ON public.saved_suburbs FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- Users can delete their own saved suburbs
CREATE POLICY "Users can delete own saved suburbs"
    ON public.saved_suburbs FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);

-- Service role has full access
CREATE POLICY "Service role has full access to saved_suburbs"
    ON public.saved_suburbs FOR ALL
    USING (auth.jwt()->>'role' = 'service_role');

-- Updated at trigger
CREATE OR REPLACE FUNCTION update_saved_suburbs_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER saved_suburbs_updated_at
    BEFORE UPDATE ON public.saved_suburbs
    FOR EACH ROW
    EXECUTE FUNCTION update_saved_suburbs_updated_at();

-- Function to track suburb views
CREATE OR REPLACE FUNCTION public.track_suburb_view(
    p_user_id UUID,
    p_suburb_id INTEGER
)
RETURNS VOID AS $$
BEGIN
    INSERT INTO public.saved_suburbs (user_id, suburb_id, last_viewed_at, view_count)
    VALUES (p_user_id, p_suburb_id, NOW(), 1)
    ON CONFLICT (user_id, suburb_id)
    DO UPDATE SET
        last_viewed_at = NOW(),
        view_count = public.saved_suburbs.view_count + 1;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get user's saved suburbs with latest data
CREATE OR REPLACE FUNCTION public.get_user_saved_suburbs(
    p_user_id UUID,
    p_favorites_only BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (
    saved_id BIGINT,
    suburb_id INTEGER,
    suburb_name TEXT,
    state TEXT,
    postcode TEXT,
    nickname TEXT,
    notes TEXT,
    is_favorite BOOLEAN,
    last_viewed_at TIMESTAMP WITH TIME ZONE,
    display_order INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        ss.id AS saved_id,
        s.id AS suburb_id,
        s.name AS suburb_name,
        s.state,
        s.postcode,
        ss.nickname,
        ss.notes,
        ss.is_favorite,
        ss.last_viewed_at,
        ss.display_order
    FROM public.saved_suburbs ss
    JOIN public.suburbs s ON s.id = ss.suburb_id
    WHERE ss.user_id = p_user_id
        AND (NOT p_favorites_only OR ss.is_favorite = TRUE)
        AND s.is_active = TRUE
    ORDER BY ss.is_favorite DESC, ss.display_order, ss.created_at;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to set display order for saved suburbs
CREATE OR REPLACE FUNCTION public.reorder_saved_suburbs(
    p_user_id UUID,
    p_suburb_ids INTEGER[]
)
RETURNS VOID AS $$
DECLARE
    v_idx INTEGER;
BEGIN
    FOR v_idx IN 1..array_length(p_suburb_ids, 1) LOOP
        UPDATE public.saved_suburbs
        SET display_order = v_idx
        WHERE user_id = p_user_id
            AND suburb_id = p_suburb_ids[v_idx];
    END LOOP;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Grant permissions
GRANT ALL ON public.saved_suburbs TO postgres, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.saved_suburbs TO authenticated;
GRANT EXECUTE ON FUNCTION public.track_suburb_view TO authenticated;
GRANT EXECUTE ON FUNCTION public.get_user_saved_suburbs TO authenticated;
GRANT EXECUTE ON FUNCTION public.reorder_saved_suburbs TO authenticated;

-- Comments
COMMENT ON TABLE public.saved_suburbs IS 'Users saved/bookmarked suburbs with custom preferences';
COMMENT ON COLUMN public.saved_suburbs.is_favorite IS 'Mark as favorite for quick access';
