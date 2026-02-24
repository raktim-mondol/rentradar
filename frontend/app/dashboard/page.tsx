'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  TrendingUp,
  TrendingDown,
  MapPin,
  AlertTriangle,
  Plus,
  ArrowUpRight,
  ArrowDownRight,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { useAppStore } from '@/lib/store';
import { formatCurrency, formatPercentage, getAffordabilityColor, getAffordabilityLabel } from '@/lib/utils';

// Mock data - in production, fetch from API
const mockSavedSuburbs = [
  {
    id: '1',
    name: 'Surry Hills',
    state: 'NSW',
    postcode: '2010',
    current_median_rent: 750,
    affordability_score: 45,
    vacancy_rate: 2.1,
    forecast_3m: 2.5,
    forecast_6m: 5.2,
    latitude: -33.8879,
    longitude: 151.2108,
  },
  {
    id: '2',
    name: 'Brunswick',
    state: 'VIC',
    postcode: '3056',
    current_median_rent: 520,
    affordability_score: 68,
    vacancy_rate: 3.8,
    forecast_3m: 1.2,
    forecast_6m: 3.1,
    latitude: -37.7757,
    longitude: 144.9617,
  },
  {
    id: '3',
    name: 'West End',
    state: 'QLD',
    postcode: '4101',
    current_median_rent: 580,
    affordability_score: 62,
    vacancy_rate: 4.2,
    forecast_3m: -0.5,
    forecast_6m: 0.8,
    latitude: -27.4767,
    longitude: 153.0049,
  },
];

const mockAlerts = [
  {
    id: '1',
    suburb_name: 'Surry Hills',
    alert_type: 'price_below',
    threshold_value: 700,
    is_active: true,
  },
  {
    id: '2',
    suburb_name: 'Brunswick',
    alert_type: 'vacancy_above',
    threshold_value: 4,
    is_active: true,
  },
];

export default function DashboardPage() {
  const { savedSuburbs, setSavedSuburbs } = useAppStore();
  const [searchQuery, setSearchQuery] = useState('');
  const [suburbs, setSuburbs] = useState(mockSavedSuburbs);

  useEffect(() => {
    setSavedSuburbs(mockSavedSuburbs);
  }, [setSavedSuburbs]);

  const totalSaved = savedSuburbs.length;
  const activeAlerts = mockAlerts.filter(a => a.is_active).length;
  const avgAffordability = savedSuburbs.length > 0
    ? Math.round(savedSuburbs.reduce((sum, s) => sum + s.affordability_score, 0) / savedSuburbs.length)
    : 0;

  const hotSuburbs = [...savedSuburbs].sort((a, b) => b.forecast_6m - a.forecast_6m).slice(0, 3);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-muted-foreground">
            Welcome back! Here's your rental intelligence overview.
          </p>
        </div>
        <div className="flex gap-2">
          <Link href="/dashboard/map">
            <Button variant="outline">
              <MapPin className="mr-2 h-4 w-4" />
              Open Map
            </Button>
          </Link>
          <Link href="/dashboard/alerts">
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              New Alert
            </Button>
          </Link>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Saved Suburbs</CardTitle>
            <MapPin className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{totalSaved}</div>
            <p className="text-xs text-muted-foreground">
              suburbs tracked
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Active Alerts</CardTitle>
            <AlertTriangle className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{activeAlerts}</div>
            <p className="text-xs text-muted-foreground">
              monitoring market
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Avg Affordability</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{avgAffordability}</div>
            <p className="text-xs text-muted-foreground">
              {getAffordabilityLabel(avgAffordability)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Market Trend</CardTitle>
            {avgAffordability >= 50 ? (
              <TrendingUp className="h-4 w-4 text-emerald-600" />
            ) : (
              <TrendingDown className="h-4 w-4 text-red-600" />
            )}
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-emerald-600">+2.3%</div>
            <p className="text-xs text-muted-foreground">
              avg. 6-month forecast
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content Grid */}
      <div className="grid gap-6 lg:grid-cols-7">
        {/* Saved Suburbs List */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Saved Suburbs</CardTitle>
            <CardDescription>
              Your tracked suburbs with latest insights
            </CardDescription>
          </CardHeader>
          <CardContent>
            {savedSuburbs.length === 0 ? (
              <div className="text-center py-8">
                <MapPin className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
                <h3 className="text-lg font-medium mb-2">No suburbs saved yet</h3>
                <p className="text-muted-foreground mb-4">
                  Start by searching for suburbs or exploring the map
                </p>
                <Link href="/dashboard/map">
                  <Button>Explore Map</Button>
                </Link>
              </div>
            ) : (
              <div className="space-y-4">
                {savedSuburbs.map((suburb) => (
                  <Link key={suburb.id} href={`/dashboard/suburb/${suburb.id}`}>
                    <div className="flex items-center justify-between p-4 rounded-lg border hover:bg-accent/50 transition-colors cursor-pointer">
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <h4 className="font-medium">{suburb.name}</h4>
                          <span className="text-xs text-muted-foreground">
                            {suburb.state} {suburb.postcode}
                          </span>
                        </div>
                        <div className="flex items-center gap-4 mt-2 text-sm">
                          <span className="text-muted-foreground">
                            {formatCurrency(suburb.current_median_rent)}/wk
                          </span>
                          <span
                            className={`flex items-center gap-1 ${
                              suburb.forecast_6m >= 0 ? 'text-emerald-600' : 'text-red-600'
                            }`}
                          >
                            {suburb.forecast_6m >= 0 ? (
                              <ArrowUpRight className="h-3 w-3" />
                            ) : (
                              <ArrowDownRight className="h-3 w-3" />
                            )}
                            {formatPercentage(suburb.forecast_6m)}
                          </span>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <div className="text-sm text-muted-foreground">Affordability</div>
                          <div className="font-medium">{suburb.affordability_score}/100</div>
                        </div>
                        <div
                          className={`h-10 w-10 rounded-full ${getAffordabilityColor(
                            suburb.affordability_score
                          )}`}
                        />
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Hot Suburbs & Quick Search */}
        <div className="lg:col-span-3 space-y-6">
          {/* Quick Search */}
          <Card>
            <CardHeader>
              <CardTitle>Quick Search</CardTitle>
              <CardDescription>
                Find a suburb to analyze
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex gap-2">
                <Input
                  placeholder="Suburb name or postcode"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                <Link href={`/dashboard/search?q=${encodeURIComponent(searchQuery)}`}>
                  <Button disabled={!searchQuery}>Go</Button>
                </Link>
              </div>
            </CardContent>
          </Card>

          {/* Hot Suburbs */}
          <Card>
            <CardHeader>
              <CardTitle>Hot Suburbs 🔥</CardTitle>
              <CardDescription>
                Top growth potential in your watchlist
              </CardDescription>
            </CardHeader>
            <CardContent>
              {hotSuburbs.length === 0 ? (
                <p className="text-sm text-muted-foreground text-center py-4">
                  Add suburbs to your watchlist to see insights
                </p>
              ) : (
                <div className="space-y-3">
                  {hotSuburbs.map((suburb, index) => (
                    <Link key={suburb.id} href={`/dashboard/suburb/${suburb.id}`}>
                      <div className="flex items-center gap-3 p-3 rounded-lg hover:bg-accent/50 transition-colors cursor-pointer">
                        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 font-semibold text-primary text-sm">
                          {index + 1}
                        </div>
                        <div className="flex-1">
                          <div className="font-medium text-sm">{suburb.name}</div>
                          <div className="text-xs text-muted-foreground">
                            {suburb.state}
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="font-medium text-sm text-emerald-600">
                            {formatPercentage(suburb.forecast_6m)}
                          </div>
                          <div className="text-xs text-muted-foreground">6m forecast</div>
                        </div>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Active Alerts */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Recent Alerts</CardTitle>
                  <CardDescription>Your monitoring activity</CardDescription>
                </div>
                <Link href="/dashboard/alerts">
                  <Button variant="ghost" size="sm">View All</Button>
                </Link>
              </div>
            </CardHeader>
            <CardContent>
              {mockAlerts.length === 0 ? (
                <p className="text-sm text-muted-foreground text-center py-4">
                  No alerts set up yet
                </p>
              ) : (
                <div className="space-y-3">
                  {mockAlerts.map((alert) => (
                    <div key={alert.id} className="p-3 rounded-lg border">
                      <div className="flex items-center justify-between">
                        <div>
                          <div className="font-medium text-sm">{alert.suburb_name}</div>
                          <div className="text-xs text-muted-foreground">
                            {alert.alert_type === 'price_below'
                              ? `Price below $${alert.threshold_value}`
                              : alert.alert_type === 'vacancy_above'
                              ? `Vacancy above ${alert.threshold_value}%`
                              : 'Custom alert'}
                          </div>
                        </div>
                        <div className="h-2 w-2 rounded-full bg-emerald-500" />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
