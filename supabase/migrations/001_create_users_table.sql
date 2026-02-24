-- ============================================================================
-- RentRadar Users Table Migration
-- ============================================================================
-- Description: Extends Supabase auth.users with additional profile information
-- Author: RentRadar Team
-- Created: 2025-02-24
-- ============================================================================

-- Enable UUID extension if not already enabled
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create custom users table that references Supabase auth.users
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT,
    phone TEXT,

    -- User Role (free_renter, premium_renter, landlord, investor, agency, admin)
    role TEXT NOT NULL DEFAULT 'free_renter',
    CONSTRAINT valid_role CHECK (role IN ('free_renter', 'premium_renter', 'landlord', 'investor', 'agency', 'admin')),

    -- Subscription details
    subscription_tier TEXT DEFAULT 'free',
    CONSTRAINT valid_subscription CHECK (subscription_tier IN ('free', 'premium', 'agency')),

    stripe_customer_id TEXT UNIQUE,

    -- Email verification and account status
    email_verified BOOLEAN DEFAULT FALSE,
    account_status TEXT DEFAULT 'active',
    CONSTRAINT valid_status CHECK (account_status IN ('active', 'suspended', 'deleted')),

    -- Security fields
    last_login_at TIMESTAMP WITH TIME ZONE,
    password_changed_at TIMESTAMP WITH TIME ZONE,
    mfa_enabled BOOLEAN DEFAULT FALSE,

    -- User preferences
    preferences JSONB DEFAULT '{
        "notifications": {
            "email": true,
            "push": true,
            "sms": false
        },
        "emailDigest": "weekly",
        "currency": "AUD",
        "timezone": "Australia/Sydney"
    }'::jsonb,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_users_email ON public.users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON public.users(role);
CREATE INDEX IF NOT EXISTS idx_users_subscription_tier ON public.users(subscription_tier);
CREATE INDEX IF NOT EXISTS idx_users_stripe_customer ON public.users(stripe_customer_id);
CREATE INDEX IF NOT EXISTS idx_users_account_status ON public.users(account_status);

-- Create a function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_users_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger to auto-update updated_at
CREATE TRIGGER set_users_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW
    EXECUTE FUNCTION update_users_updated_at();

-- Add helpful comment
COMMENT ON TABLE public.users IS 'Extended user profile data linked to Supabase auth.users';
COMMENT ON COLUMN public.users.role IS 'User role: free_renter, premium_renter, landlord, investor, agency, admin';
COMMENT ON COLUMN public.users.subscription_tier IS 'Current subscription tier: free, premium, agency';
COMMENT ON COLUMN public.users.preferences IS 'User preferences stored as JSONB for flexibility';
