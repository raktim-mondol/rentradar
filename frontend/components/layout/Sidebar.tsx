'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { cn } from '@/lib/utils';
import {
  Home,
  Map,
  Bell,
  TrendingUp,
  Calculator,
  Settings,
  FileText,
  Building2,
  Heart,
  Key,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAppStore } from '@/lib/store';
import { useState, useEffect } from 'react';

const navigation = [
  { name: 'Dashboard', href: '/dashboard', icon: Home },
  { name: 'Saved Suburbs', href: '/dashboard/saved', icon: Heart },
  { name: 'Map View', href: '/dashboard/map', icon: Map },
  { name: 'Alerts', href: '/dashboard/alerts', icon: Bell },
  { name: 'Landlord Appraisal', href: '/dashboard/appraisal', icon: Calculator },
  { name: 'Investor Yields', href: '/dashboard/yields', icon: TrendingUp },
  { name: 'API Integration', href: '/dashboard/api', icon: Key },
  { name: 'Reports', href: '/dashboard/reports', icon: FileText },
  { name: 'Settings', href: '/dashboard/settings', icon: Settings },
];

interface SidebarProps {
  className?: string;
}

export function Sidebar({ className }: SidebarProps) {
  const pathname = usePathname();
  const { user, sidebarOpen, setSidebarOpen } = useAppStore();
  const [isMobile, setIsMobile] = useState(false);
  const [isOpen, setIsOpen] = useState(sidebarOpen);

  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768);
    };
    checkMobile();
    window.addEventListener('resize', checkMobile);
    return () => window.removeEventListener('resize', checkMobile);
  }, []);

  useEffect(() => {
    setIsOpen(sidebarOpen);
  }, [sidebarOpen]);

  // Close sidebar on mobile when route changes
  useEffect(() => {
    if (isMobile) {
      setIsOpen(false);
      setSidebarOpen(false);
    }
  }, [pathname, isMobile, setSidebarOpen]);

  const toggleSidebar = () => {
    const newState = !isOpen;
    setIsOpen(newState);
    setSidebarOpen(newState);
  };

  // Agency-only navigation items
  const agencyNavigation = user?.role === 'agency'
    ? [{ name: 'Team Management', href: '/dashboard/team', icon: Building2 }]
    : [];

  const allNavigation = [...navigation.slice(0, 8), ...agencyNavigation, navigation[navigation.length - 1]];

  return (
    <>
      {/* Mobile backdrop */}
      {isMobile && isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 md:hidden"
          onClick={() => toggleSidebar()}
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          'fixed left-0 top-16 z-40 h-[calc(100vh-4rem)] border-r bg-background transition-transform duration-300 ease-in-out',
          isOpen ? 'translate-x-0' : '-translate-x-full',
          'md:translate-x-0 md:static md:z-auto',
          isOpen && !isMobile ? 'w-64' : 'md:w-16',
          className
        )}
      >
        <div className="flex h-full flex-col">
          {/* Toggle button */}
          <div className="flex justify-end p-2 md:pr-2">
            <Button
              variant="ghost"
              size="icon"
              className="hidden md:flex h-8 w-8"
              onClick={toggleSidebar}
            >
              {isOpen ? (
                <ChevronLeft className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </Button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 space-y-1 px-2 py-4">
            {allNavigation.map((item) => {
              const isActive = pathname === item.href || pathname?.startsWith(item.href + '/');
              const Icon = item.icon;

              return (
                <Link
                  key={item.name}
                  href={item.href}
                  className={cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-primary text-primary-foreground'
                      : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
                    !isOpen && !isMobile && 'justify-center px-2'
                  )}
                >
                  <Icon className="h-5 w-5 flex-shrink-0" />
                  {(isOpen || isMobile) && <span>{item.name}</span>}
                </Link>
              );
            })}
          </nav>

          {/* User role badge */}
          <div className="border-t p-4">
            <div
              className={cn(
                'flex items-center gap-2 rounded-lg bg-muted p-3',
                !isOpen && !isMobile && 'justify-center'
              )}
            >
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10">
                <span className="text-xs font-semibold text-primary">
                  {user?.role?.substring(0, 2).toUpperCase() || 'US'}
                </span>
              </div>
              {(isOpen || isMobile) && (
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium truncate">{user?.role || 'User'}</p>
                  <p className="text-xs text-muted-foreground truncate capitalize">
                    {user?.subscription_tier || 'Free'} Plan
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
