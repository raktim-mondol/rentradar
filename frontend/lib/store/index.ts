import { create } from 'zustand';
import { persist } from 'zustand/middleware';

import type { Database } from '@/lib/supabase/types';

type User = Database['public']['Tables']['users']['Row'];
type Suburb = Database['public']['Tables']['suburbs']['Row'];
type Alert = Database['public']['Tables']['alerts']['Row'];
type SavedSuburb = Database['public']['Tables']['saved_suburbs']['Row'];

interface AppState {
  // User state
  user: User | null;
  setUser: (user: User | null) => void;

  // Sidebar state
  sidebarOpen: boolean;
  setSidebarOpen: (open: boolean) => void;

  // Saved suburbs
  savedSuburbs: Suburb[];
  setSavedSuburbs: (suburbs: Suburb[]) => void;
  addSavedSuburb: (suburb: Suburb) => void;
  removeSavedSuburb: (suburbId: string) => void;

  // Alerts
  alerts: Alert[];
  setAlerts: (alerts: Alert[]) => void;
  addAlert: (alert: Alert) => void;
  updateAlert: (alertId: string, updates: Partial<Alert>) => void;
  removeAlert: (alertId: string) => void;

  // Map state
  mapFilters: {
    layer: 'vacancy' | 'forecast' | 'affordability';
    state: string | 'all';
  };
  setMapFilters: (filters: Partial<AppState['mapFilters']>) => void;

  // Search state
  searchQuery: string;
  setSearchQuery: (query: string) => void;
  searchResults: Suburb[];
  setSearchResults: (results: Suburb[]) => void;

  // Notification state
  notifications: Array<{
    id: string;
    type: 'success' | 'error' | 'info' | 'warning';
    message: string;
    timestamp: Date;
  }>;
  addNotification: (notification: Omit<AppState['notifications'][0], 'id' | 'timestamp'>) => void;
  removeNotification: (id: string) => void;

  // Reset state
  reset: () => void;
}

const initialState = {
  user: null,
  sidebarOpen: true,
  savedSuburbs: [],
  alerts: [],
  mapFilters: {
    layer: 'vacancy',
    state: 'all',
  },
  searchQuery: '',
  searchResults: [],
  notifications: [],
};

export const useAppStore = create<AppState>()(
  persist(
    (set, get) => ({
      ...initialState,

      setUser: (user) => set({ user }),

      setSidebarOpen: (open) => set({ sidebarOpen: open }),

      setSavedSuburbs: (suburbs) => set({ savedSuburbs: suburbs }),

      addSavedSuburb: (suburb) =>
        set((state) => ({
          savedSuburbs: [...state.savedSuburbs, suburb],
        })),

      removeSavedSuburb: (suburbId) =>
        set((state) => ({
          savedSuburbs: state.savedSuburbs.filter((s) => s.id !== suburbId),
        })),

      setAlerts: (alerts) => set({ alerts }),

      addAlert: (alert) =>
        set((state) => ({
          alerts: [...state.alerts, alert],
        })),

      updateAlert: (alertId, updates) =>
        set((state) => ({
          alerts: state.alerts.map((a) =>
            a.id === alertId ? { ...a, ...updates } : a
          ),
        })),

      removeAlert: (alertId) =>
        set((state) => ({
          alerts: state.alerts.filter((a) => a.id !== alertId),
        })),

      setMapFilters: (filters) =>
        set((state) => ({
          mapFilters: { ...state.mapFilters, ...filters },
        })),

      setSearchQuery: (query) => set({ searchQuery: query }),

      setSearchResults: (results) => set({ searchResults: results }),

      addNotification: (notification) =>
        set((state) => ({
          notifications: [
            ...state.notifications,
            {
              ...notification,
              id: Math.random().toString(36).substring(7),
              timestamp: new Date(),
            },
          ],
        })),

      removeNotification: (id) =>
        set((state) => ({
          notifications: state.notifications.filter((n) => n.id !== id),
        })),

      reset: () => set(initialState),
    }),
    {
      name: 'rentradar-storage',
      partialize: (state) => ({
        sidebarOpen: state.sidebarOpen,
        mapFilters: state.mapFilters,
      }),
    }
  )
);
