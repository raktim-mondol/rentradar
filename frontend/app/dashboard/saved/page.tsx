'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { MapPin, Heart, Trash2, TrendingUp, TrendingDown, ArrowUpRight, ArrowDownRight } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { useAppStore } from '@/lib/store';
import { formatCurrency, formatPercentage, getAffordabilityColor, getAffordabilityLabel } from '@/lib/utils';

// Mock saved suburbs data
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
  {
    id: '4',
    name: 'Fremantle',
    state: 'WA',
    postcode: '6160',
    current_median_rent: 480,
    affordability_score: 72,
    vacancy_rate: 3.2,
    forecast_3m: 0.8,
    forecast_6m: 2.1,
    latitude: -32.0569,
    longitude: 115.7575,
  },
  {
    id: '5',
    name: 'North Adelaide',
    state: 'SA',
    postcode: '5006',
    current_median_rent: 550,
    affordability_score: 55,
    vacancy_rate: 2.8,
    forecast_3m: 1.5,
    forecast_6m: 3.5,
    latitude: -34.9049,
    longitude: 138.6008,
  },
];

const SORT_OPTIONS = [
  { value: 'name', label: 'Name' },
  { value: 'rent-low', label: 'Rent (Low to High)' },
  { value: 'rent-high', label: 'Rent (High to Low)' },
  { value: 'affordability', label: 'Affordability' },
  { value: 'vacancy', label: 'Vacancy Rate' },
  { value: 'forecast', label: 'Forecast Growth' },
];

export default function SavedSuburbsPage() {
  const { savedSuburbs, setSavedSuburbs, removeSavedSuburb } = useAppStore();
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('name');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');

  useEffect(() => {
    setSavedSuburbs(mockSavedSuburbs);
  }, [setSavedSuburbs]);

  const filteredAndSortedSuburbs = savedSuburbs
    .filter((suburb) => {
      const matchesSearch =
        !searchQuery ||
        suburb.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        suburb.state.toLowerCase().includes(searchQuery.toLowerCase()) ||
        suburb.postcode.includes(searchQuery);
      return matchesSearch;
    })
    .sort((a, b) => {
      switch (sortBy) {
        case 'name':
          return a.name.localeCompare(b.name);
        case 'rent-low':
          return a.current_median_rent - b.current_median_rent;
        case 'rent-high':
          return b.current_median_rent - a.current_median_rent;
        case 'affordability':
          return b.affordability_score - a.affordability_score;
        case 'vacancy':
          return a.vacancy_rate - b.vacancy_rate;
        case 'forecast':
          return b.forecast_6m - a.forecast_6m;
        default:
          return 0;
      }
    });

  const handleRemove = (id: string) => {
    removeSavedSuburb(id);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Saved Suburbs</h1>
          <p className="text-muted-foreground">
            {savedSuburbs.length} suburbs in your watchlist
          </p>
        </div>
        <Link href="/dashboard/map">
          <Button>
            <MapPin className="mr-2 h-4 w-4" />
            Explore Map
          </Button>
        </Link>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="py-4">
          <div className="flex flex-col md:flex-row gap-4">
            <div className="flex-1">
              <Input
                placeholder="Search saved suburbs..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
            >
              {SORT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <Button
                variant={viewMode === 'grid' ? 'default' : 'outline'}
                size="icon"
                onClick={() => setViewMode('grid')}
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
                </svg>
              </Button>
              <Button
                variant={viewMode === 'list' ? 'default' : 'outline'}
                size="icon"
                onClick={() => setViewMode('list')}
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Suburbs Grid/List */}
      {filteredAndSortedSuburbs.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-16">
            <Heart className="h-16 w-16 text-muted-foreground mb-4" />
            <h3 className="text-lg font-semibold mb-2">No saved suburbs</h3>
            <p className="text-muted-foreground text-center max-w-sm mb-4">
              {searchQuery
                ? 'No suburbs match your search'
                : 'Start exploring and save suburbs to track them here'}
            </p>
            {!searchQuery && (
              <Link href="/dashboard/map">
                <Button>Explore Suburbs</Button>
              </Link>
            )}
          </CardContent>
        </Card>
      ) : viewMode === 'grid' ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filteredAndSortedSuburbs.map((suburb) => (
            <Link key={suburb.id} href={`/dashboard/suburb/${suburb.id}`}>
              <Card className="hover:shadow-lg transition-shadow cursor-pointer h-full">
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <CardTitle className="text-lg">{suburb.name}</CardTitle>
                      <CardDescription>
                        {suburb.state} • {suburb.postcode}
                      </CardDescription>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8 text-destructive hover:text-destructive"
                      onClick={(e) => {
                        e.preventDefault();
                        handleRemove(suburb.id);
                      }}
                    >
                      <Heart className="h-4 w-4 fill-current" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Median Rent</span>
                      <span className="font-semibold">{formatCurrency(suburb.current_median_rent)}/wk</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Affordability</span>
                      <div className="flex items-center gap-2">
                        <div
                          className={`h-3 w-12 rounded-full ${getAffordabilityColor(
                            suburb.affordability_score
                          )}`}
                        />
                        <span className="text-sm font-medium">{suburb.affordability_score}/100</span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Vacancy Rate</span>
                      <span className="text-sm font-medium">{suburb.vacancy_rate.toFixed(1)}%</span>
                    </div>
                    <div className="flex items-center justify-between pt-2 border-t">
                      <span className="text-sm text-muted-foreground">6M Forecast</span>
                      <span
                        className={`flex items-center gap-1 font-medium ${
                          suburb.forecast_6m >= 0 ? 'text-emerald-600' : 'text-red-600'
                        }`}
                      >
                        {suburb.forecast_6m >= 0 ? (
                          <TrendingUp className="h-4 w-4" />
                        ) : (
                          <TrendingDown className="h-4 w-4" />
                        )}
                        {formatPercentage(suburb.forecast_6m)}
                      </span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      ) : (
        <Card>
          <CardContent className="p-0">
            <div className="divide-y">
              {filteredAndSortedSuburbs.map((suburb) => (
                <Link key={suburb.id} href={`/dashboard/suburb/${suburb.id}`}>
                  <div className="flex items-center gap-4 p-4 hover:bg-accent/50 transition-colors cursor-pointer">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <h4 className="font-medium">{suburb.name}</h4>
                        <Badge variant="outline" className="text-xs">
                          {suburb.state}
                        </Badge>
                      </div>
                      <p className="text-sm text-muted-foreground">{suburb.postcode}</p>
                    </div>
                    <div className="text-center px-4">
                      <p className="text-xs text-muted-foreground">Median Rent</p>
                      <p className="font-semibold">{formatCurrency(suburb.current_median_rent)}</p>
                    </div>
                    <div className="text-center px-4">
                      <p className="text-xs text-muted-foreground">Affordability</p>
                      <p className="font-semibold">{suburb.affordability_score}/100</p>
                    </div>
                    <div className="text-center px-4">
                      <p className="text-xs text-muted-foreground">Vacancy</p>
                      <p className="font-semibold">{suburb.vacancy_rate.toFixed(1)}%</p>
                    </div>
                    <div className="text-center px-4">
                      <p className="text-xs text-muted-foreground">6M Forecast</p>
                      <p
                        className={`font-semibold flex items-center gap-1 ${
                          suburb.forecast_6m >= 0 ? 'text-emerald-600' : 'text-red-600'
                        }`}
                      >
                        {suburb.forecast_6m >= 0 ? (
                          <ArrowUpRight className="h-4 w-4" />
                        ) : (
                          <ArrowDownRight className="h-4 w-4" />
                        )}
                        {formatPercentage(suburb.forecast_6m)}
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="text-destructive hover:text-destructive"
                      onClick={(e) => {
                        e.preventDefault();
                        handleRemove(suburb.id);
                      }}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </Link>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
