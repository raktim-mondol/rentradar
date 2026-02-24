export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export interface Database {
  public: {
    Tables: {
      users: {
        Row: {
          id: string
          email: string
          full_name: string | null
          role: 'renter' | 'landlord' | 'investor' | 'agency' | 'admin'
          subscription_tier: 'free' | 'renter' | 'investor' | 'agency'
          avatar_url: string | null
          created_at: string
          updated_at: string
        }
        Insert: {
          id: string
          email: string
          full_name?: string | null
          role?: 'renter' | 'landlord' | 'investor' | 'agency' | 'admin'
          subscription_tier?: 'free' | 'renter' | 'investor' | 'agency'
          avatar_url?: string | null
          created_at?: string
          updated_at?: string
        }
        Update: {
          id?: string
          email?: string
          full_name?: string | null
          role?: 'renter' | 'landlord' | 'investor' | 'agency' | 'admin'
          subscription_tier?: 'free' | 'renter' | 'investor' | 'agency'
          avatar_url?: string | null
          created_at?: string
          updated_at?: string
        }
      }
      suburbs: {
        Row: {
          id: string
          name: string
          state: string
          postcode: string
          latitude: number
          longitude: number
          current_median_rent: number
          affordability_score: number
          vacancy_rate: number
          forecast_3m: number
          forecast_6m: number
          created_at: string
          updated_at: string
        }
        Insert: {
          id?: string
          name: string
          state: string
          postcode: string
          latitude: number
          longitude: number
          current_median_rent: number
          affordability_score: number
          vacancy_rate: number
          forecast_3m: number
          forecast_6m: number
          created_at?: string
          updated_at?: string
        }
        Update: {
          id?: string
          name?: string
          state?: string
          postcode?: string
          latitude?: number
          longitude?: number
          current_median_rent?: number
          affordability_score?: number
          vacancy_rate?: number
          forecast_3m?: number
          forecast_6m?: number
          created_at?: string
          updated_at?: string
        }
      }
      saved_suburbs: {
        Row: {
          id: string
          user_id: string
          suburb_id: string
          created_at: string
        }
        Insert: {
          id?: string
          user_id: string
          suburb_id: string
          created_at?: string
        }
        Update: {
          id?: string
          user_id?: string
          suburb_id?: string
          created_at?: string
        }
      }
      alerts: {
        Row: {
          id: string
          user_id: string
          suburb_id: string | null
          alert_type: 'price_below' | 'price_above' | 'vacancy_below' | 'vacancy_above' | 'forecast_above'
          threshold_value: number
          notification_channels: ('email' | 'push' | 'sms' | 'in_app')[]
          is_active: boolean
          created_at: string
          updated_at: string
        }
        Insert: {
          id?: string
          user_id: string
          suburb_id?: string | null
          alert_type: 'price_below' | 'price_above' | 'vacancy_below' | 'vacancy_above' | 'forecast_above'
          threshold_value: number
          notification_channels: ('email' | 'push' | 'sms' | 'in_app')[]
          is_active?: boolean
          created_at?: string
          updated_at?: string
        }
        Update: {
          id?: string
          user_id?: string
          suburb_id?: string | null
          alert_type?: 'price_below' | 'price_above' | 'vacancy_below' | 'vacancy_above' | 'forecast_above'
          threshold_value?: number
          notification_channels?: ('email' | 'push' | 'sms' | 'in_app')[]
          is_active?: boolean
          created_at?: string
          updated_at?: string
        }
      }
      alert_history: {
        Row: {
          id: string
          alert_id: string
          triggered_at: string
          value: number
          message: string
        }
        Insert: {
          id?: string
          alert_id: string
          triggered_at?: string
          value: number
          message: string
        }
        Update: {
          id?: string
          alert_id?: string
          triggered_at?: string
          value?: number
          message?: string
        }
      }
      api_keys: {
        Row: {
          id: string
          user_id: string
          key_prefix: string
          rate_limit_tier: 'basic' | 'professional' | 'enterprise'
          requests_per_month: number
          requests_used: number
          last_used_at: string | null
          created_at: string
          expires_at: string | null
          is_active: boolean
        }
        Insert: {
          id?: string
          user_id: string
          key_prefix: string
          rate_limit_tier?: 'basic' | 'professional' | 'enterprise'
          requests_per_month?: number
          requests_used?: number
          last_used_at?: string | null
          created_at?: string
          expires_at?: string | null
          is_active?: boolean
        }
        Update: {
          id?: string
          user_id?: string
          key_prefix?: string
          rate_limit_tier?: 'basic' | 'professional' | 'enterprise'
          requests_per_month?: number
          requests_used?: number
          last_used_at?: string | null
          created_at?: string
          expires_at?: string | null
          is_active?: boolean
        }
      }
      demographics: {
        Row: {
          id: string
          suburb_id: string
          population: number
          median_age: number
          median_income: number
          occupation_distribution: Json
          transport_access_score: number
          updated_at: string
        }
        Insert: {
          id?: string
          suburb_id: string
          population: number
          median_age: number
          median_income: number
          occupation_distribution?: Json
          transport_access_score: number
          updated_at?: string
        }
        Update: {
          id?: string
          suburb_id?: string
          population?: number
          median_age?: number
          median_income?: number
          occupation_distribution?: Json
          transport_access_score?: number
          updated_at?: string
        }
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      [_ in never]: never
    }
    Enums: {
      subscription_tier: 'free' | 'renter' | 'investor' | 'agency'
      user_role: 'renter' | 'landlord' | 'investor' | 'agency' | 'admin'
      alert_type: 'price_below' | 'price_above' | 'vacancy_below' | 'vacancy_above' | 'forecast_above'
    }
  }
}
