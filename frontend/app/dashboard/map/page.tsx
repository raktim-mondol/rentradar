'use client';

import { useState, useMemo } from 'react';
import { useRouter } from 'next/navigation';

import MapView from '@/components/map/MapView';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { MapPin, Search, Filter } from 'lucide-react';

const AUSTRALIAN_STATES = [
  { value: 'all', label: 'All States' },
  { value: 'NSW', label: 'New South Wales' },
  { value: 'VIC', label: 'Victoria' },
  { value: 'QLD', label: 'Queensland' },
  { value: 'WA', label: 'Western Australia' },
  { value: 'SA', label: 'South Australia' },
  { value: 'TAS', label: 'Tasmania' },
  { value: 'ACT', label: 'Australian Capital Territory' },
  { value: 'NT', label: 'Northern Territory' },
];

// Mock suburb data with simplified geometry (in production, load from API)
const mockSuburbs = [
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
    geometry: {
      type: 'Polygon' as const,
      coordinates: [[[151.20, -33.89], [151.22, -33.89], [151.22, -33.88], [151.20, -33.88], [151.20, -33.89]]] as number[][][],
    },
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
    geometry: {
      type: 'Polygon' as const,
      coordinates: [[[144.95, -37.78], [144.97, -37.78], [144.97, -37.77], [144.95, -37.77], [144.95, -37.78]]] as number[][][],
    },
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
    geometry: {
      type: 'Polygon' as const,
      coordinates: [[[152.99, -27.48], [153.02, -27.48], [153.02, -27.47], [152.99, -27.47], [152.99, -27.48]]] as number[][][],
    },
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
    geometry: {
      type: 'Polygon' as const,
      coordinates: [[[115.74, -32.06], [115.77, -32.06], [115.77, -32.05], [115.74, -32.05], [115.74, -32.06]]] as number[][][],
    },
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
    geometry: {
      type: 'Polygon' as const,
      coordinates: [[[138.59, -34.91], [138.61, -34.91], [138.61, -34.90], [138.59, -34.90], [138.59, -34.91]]] as number[][][],
    },
  },
];

const STATE_CENTERS: Record<string, { lat: number; lng: number }> = {
  all: { lat: -25.2744, lng: 133.7751 },
  NSW: { lat: -32.5, lng: 149.5 },
  VIC: { lat: -37.5, lng: 144.5 },
  QLD: { lat: -22.5, lng: 145.5 },
  WA: { lat: -25.5, lng: 122.5 },
  SA: { lat: -30.5, lng: 136.5 },
  TAS: { lat: -42, lng: 147 },
  ACT: { lat: -35.5, lng: 149 },
  NT: { lat: -19, lng: 134 },
};

export default function MapPage() {
  const router = useRouter();
  const [selectedState, setSelectedState] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [center, setCenter] = useState(STATE_CENTERS.all);

  const filteredSuburbs = useMemo(() => {
    return mockSuburbs.filter((suburb) => {
      const matchesState = selectedState === 'all' || suburb.state === selectedState;
      const matchesSearch =
        !searchQuery ||
        suburb.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        suburb.postcode.includes(searchQuery);
      return matchesState && matchesSearch;
    });
  }, [selectedState, searchQuery]);

  const handleSuburbClick = (suburb: any) => {
    router.push(`/dashboard/suburb/${suburb.id}`);
  };

  const handleStateChange = (state: string) => {
    setSelectedState(state);
    setCenter(STATE_CENTERS[state] || STATE_CENTERS.all);
  };

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col">
      <div className="mb-4 flex flex-col md:flex-row gap-4 items-start md:items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Interactive Map</h1>
          <p className="text-muted-foreground">
            Explore vacancy rates, affordability, and rent forecasts across Australia
          </p>
        </div>

        <div className="flex flex-wrap gap-3 items-center">
          {/* State Filter */}
          <div className="flex items-center gap-2">
            <Label htmlFor="state-filter" className="text-sm">
              <Filter className="h-4 w-4 mr-1" />
              State:
            </Label>
            <Select value={selectedState} onValueChange={handleStateChange}>
              <SelectTrigger id="state-filter" className="w-40">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {AUSTRALIAN_STATES.map((state) => (
                  <SelectItem key={state.value} value={state.value}>
                    {state.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search suburbs..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-10 w-64"
            />
          </div>
        </div>
      </div>

      {/* Map Container */}
      <div className="flex-1 rounded-xl overflow-hidden border">
        <MapView
          suburbs={filteredSuburbs}
          center={center}
          zoom={selectedState === 'all' ? 4 : 8}
          onSuburbClick={handleSuburbClick}
          className="h-full"
        />
      </div>

      {/* Legend Card (fixed at bottom right on mobile) */}
      <Card className="md:hidden mt-4">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Map Layers</CardTitle>
        </CardHeader>
        <CardContent className="text-xs text-muted-foreground">
          Use the layer selector on the map to switch between vacancy rate, rent forecast,
          and affordability score views.
        </CardContent>
      </Card>
    </div>
  );
}
