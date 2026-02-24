import { createBrowserClient } from '@supabase/ssr';
import { createClient } from '@supabase/supabase-js';

import type { Database } from './types';

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL || '';
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || '';

export function createBrowserSupabaseClient() {
  return createBrowserClient<Database>(supabaseUrl, supabaseAnonKey);
}

export const supabase = createClient<Database>(supabaseUrl, supabaseAnonKey);

export type { Database };
