'use client';

import { useState } from 'react';
import Link from 'next/link';
import {
  TrendingUp,
  TrendingDown,
  MapPin,
  Plus,
  Flame,
  ArrowUpRight,
  ArrowDownRight,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { formatPercentage, formatCurrency } from '@/lib/utils';

// Mock yield data
const yieldData = [
  {
    id: '1',
    name: 'Surry Hills',
    state: 'NSW',
    postcode: '2010',
    rental_yield: 3.8,
    capital_growth: 8.5,
    days_on_market: 18,
    price_to_rent_ratio: 28,
    trend: 'up',
  },
  {
    id: '2',
    name: 'Brunswick',
    state: 'VIC',
    postcode: '3056',
    rental_yield: 4.2,
    capital_growth: 6.2,
    days_on_market: 22,
    price_to_rent_ratio: 25,
    trend: 'up',
  },
  {
    id: '3',
    name: 'West End',
    state: 'QLD',
    postcode: '4101',
    rental_yield: 5.1,
    capital_growth: 4.8,
    days_on_market: 28,
    price_to_rent_ratio: 22,
    trend: 'stable',
  },
  {
    id: '4',
    name: 'Fremantle',
    state: 'WA',
    postcode: '6160',
    rental_yield: 4.8,
    capital_growth: 3.5,
    days_on_market: 35,
    price_to_rent_ratio: 24,
    trend: 'down',
  },
  {
    id: '5',
    name: 'Adelaide CBD',
    state: 'SA',
    postcode: '5000',
    rental_yield: 5.5,
    capital_growth: 2.1,
    days_on_market: 42,
    price_to_rent_ratio: 20,
    trend: 'stable',
  },
];

const hotspots = [...yieldData]
  .sort((a, b) => b.rental_yield - a.rental_yield)
  .slice(0, 3);

export default function YieldsPage() {
  const [watchlist, setWatchlist] = useState(['1', '2', '3']);

  const isInWatchlist = (id: string) => watchlist.includes(id);
  const toggleWatchlist = (id: string) => {
    setWatchlist((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const getYieldColor = (yield_: number) => {
    if (yield_ >= 5) return 'text-emerald-600';
    if (yield_ >= 4) return 'text-teal-600';
    if (yield_ >= 3) return 'text-yellow-600';
    return 'text-red-600';
  };

  const getGrowthColor = (growth: number) => {
    if (growth >= 6) return 'text-emerald-600';
    if (growth >= 3) return 'text-teal-600';
    if (growth >= 0) return 'text-yellow-600';
    return 'text-red-600';
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Investor Yields</h1>
          <p className="text-muted-foreground">
            Track rental yields and capital growth across your watchlist
          </p>
        </div>
        <Link href="/dashboard/map">
          <Button variant="outline">
            <MapPin className="mr-2 h-4 w-4" />
            Explore Map
          </Button>
        </Link>
      </div>

      {/* Summary Stats */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Avg. Rental Yield</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-emerald-600">
              {(yieldData.reduce((sum, y) => sum + y.rental_yield, 0) / yieldData.length).toFixed(1)}%
            </div>
            <p className="text-xs text-muted-foreground">across watchlist</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Avg. Capital Growth</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-emerald-600">
              {(yieldData.reduce((sum, y) => sum + y.capital_growth, 0) / yieldData.length).toFixed(1)}%
            </div>
            <p className="text-xs text-muted-foreground">12-month forecast</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Avg. Days on Market</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {Math.round(yieldData.reduce((sum, y) => sum + y.days_on_market, 0) / yieldData.length)}
            </div>
            <p className="text-xs text-muted-foreground">lower is better</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Hotspots</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{hotspots.length}</div>
            <p className="text-xs text-muted-foreground">high yield areas</p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Yield Rankings */}
        <div className="lg:col-span-2 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Yield Rankings</CardTitle>
              <CardDescription>
                Sorted by rental yield (highest first)
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {[...yieldData]
                  .sort((a, b) => b.rental_yield - a.rental_yield)
                  .map((suburb, index) => (
                    <Link key={suburb.id} href={`/dashboard/suburb/${suburb.id}`}>
                      <div className="flex items-center gap-4 p-4 rounded-lg border hover:bg-accent/50 transition-colors cursor-pointer">
                        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 font-semibold text-primary text-sm">
                          {index + 1}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <h4 className="font-medium">{suburb.name}</h4>
                            <Badge variant="outline" className="text-xs">
                              {suburb.state}
                            </Badge>
                            {index < 3 && (
                              <Badge className="bg-orange-500">
                                <Flame className="h-3 w-3 mr-1" />
                                Hotspot
                              </Badge>
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground">{suburb.postcode}</p>
                        </div>
                        <div className="text-center px-3">
                          <p className="text-xs text-muted-foreground">Rental Yield</p>
                          <p className={`font-bold text-lg ${getYieldColor(suburb.rental_yield)}`}>
                            {suburb.rental_yield.toFixed(1)}%
                          </p>
                        </div>
                        <div className="text-center px-3">
                          <p className="text-xs text-muted-foreground">Cap Growth</p>
                          <p className={`font-semibold ${getGrowthColor(suburb.capital_growth)}`}>
                            {formatPercentage(suburb.capital_growth)}
                          </p>
                        </div>
                        <div className="text-center px-3">
                          <p className="text-xs text-muted-foreground">Days on Market</p>
                          <p className="font-semibold">{suburb.days_on_market}</p>
                        </div>
                        <Button
                          variant={isInWatchlist(suburb.id) ? 'default' : 'outline'}
                          size="icon"
                          onClick={(e) => {
                            e.preventDefault();
                            toggleWatchlist(suburb.id);
                          }}
                        >
                          {isInWatchlist(suburb.id) ? '✓' : '+'}
                        </Button>
                      </div>
                    </Link>
                  ))}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          {/* Top Hotspots */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Flame className="h-5 w-5 text-orange-500" />
                Top Hotspots
              </CardTitle>
              <CardDescription>Highest rental yields</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {hotspots.map((suburb, index) => (
                  <Link key={suburb.id} href={`/dashboard/suburb/${suburb.id}`}>
                    <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50 hover:bg-accent/50 transition-colors cursor-pointer">
                      <div className="flex h-8 w-8 items-center justify-center rounded-full bg-orange-500 text-white font-bold text-sm">
                        {index + 1}
                      </div>
                      <div className="flex-1">
                        <h4 className="font-medium text-sm">{suburb.name}</h4>
                        <p className="text-xs text-muted-foreground">{suburb.state}</p>
                      </div>
                      <div className="text-right">
                        <p className={`font-bold ${getYieldColor(suburb.rental_yield)}`}>
                          {suburb.rental_yield.toFixed(1)}%
                        </p>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Investment Insights */}
          <Card>
            <CardHeader>
              <CardTitle>Investment Insights</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                <p className="text-sm font-medium text-emerald-700">Best Yield: Adelaide CBD</p>
                <p className="text-xs text-emerald-600">5.5% rental yield with low entry price</p>
              </div>
              <div className="p-3 rounded-lg bg-blue-500/10 border border-blue-500/20">
                <p className="text-sm font-medium text-blue-700">Best Growth: Surry Hills</p>
                <p className="text-xs text-blue-600">8.5% capital growth forecast</p>
              </div>
              <div className="p-3 rounded-lg bg-purple-500/10 border border-purple-500/20">
                <p className="text-sm font-medium text-purple-700">Balanced: West End</p>
                <p className="text-xs text-purple-600">Good yield + stable growth</p>
              </div>
            </CardContent>
          </Card>

          {/* Add to Watchlist CTA */}
          <Card>
            <CardContent className="pt-6">
              <div className="text-center">
                <MapPin className="h-10 w-10 mx-auto text-muted-foreground mb-3" />
                <h3 className="font-medium mb-2">Expand Your Watchlist</h3>
                <p className="text-sm text-muted-foreground mb-4">
                  Add more suburbs to compare yields and find opportunities
                </p>
                <Link href="/dashboard/map">
                  <Button size="sm" className="w-full">
                    <Plus className="mr-2 h-4 w-4" />
                    Explore Suburbs
                  </Button>
                </Link>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
