'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';
import Map, {
  Marker,
  Popup,
  NavigationControl,
  FullscreenControl,
  ScaleControl,
  GeolocateControl,
  Layer,
  Source,
  type MapRef,
  type MapStyle,
} from 'react-map-gl';
import mapboxgl from 'mapbox-gl';
import 'mapbox-gl/dist/mapbox-gl.css';

import { cn, getVacancyColor, formatCurrency } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { MapPin, Layers } from 'lucide-react';

interface SuburbFeature {
  id: string;
  name: string;
  state: string;
  postcode: string;
  current_median_rent: number;
  affordability_score: number;
  vacancy_rate: number;
  forecast_3m: number;
  forecast_6m: number;
  geometry: {
    type: 'Polygon';
    coordinates: number[][][];
  };
}

interface MapViewProps {
  suburbs?: SuburbFeature[];
  center?: { lat: number; lng: number };
  zoom?: number;
  onSuburbClick?: (suburb: SuburbFeature) => void;
  className?: string;
}

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || '';

const initialView = {
  latitude: -33.8688,
  longitude: 151.2093,
  zoom: 10,
};

const colorScales = {
  vacancy: [
    [0, '#ef4444'],    // red - very low vacancy
    [1, '#f97316'],    // orange
    [2, '#eab308'],    // yellow
    [3, '#14b8a6'],    // teal
    [5, '#10b981'],    // green - high vacancy
  ],
  forecast: [
    [-10, '#ef4444'],  // red - decreasing
    [-5, '#f97316'],   // orange
    [0, '#eab308'],    // yellow - flat
    [5, '#14b8a6'],    // teal
    [10, '#10b981'],   // green - increasing
  ],
  affordability: [
    [0, '#ef4444'],    // red - not affordable
    [20, '#f97316'],   // orange
    [40, '#eab308'],   // yellow
    [60, '#14b8a6'],   // teal
    [80, '#10b981'],   // green - very affordable
  ],
};

export function MapView({
  suburbs = [],
  center,
  zoom = 10,
  onSuburbClick,
  className,
}: MapViewProps) {
  const mapRef = useRef<MapRef>(null);
  const [viewState, setViewState] = useState({
    latitude: center?.lat || initialView.latitude,
    longitude: center?.lng || initialView.longitude,
    zoom,
  });
  const [selectedLayer, setSelectedLayer] = useState<'vacancy' | 'forecast' | 'affordability'>('vacancy');
  const [hoveredSuburb, setHoveredSuburb] = useState<SuburbFeature | null>(null);
  const [selectedSuburb, setSelectedSuburb] = useState<SuburbFeature | null>(null);
  const [cursor, setCursor] = useState<string>('pointer');

  // Generate GeoJSON data from suburbs
  const geojsonData = React.useMemo(() => ({
    type: 'FeatureCollection' as const,
    features: suburbs.map((suburb) => ({
      type: 'Feature' as const,
      id: suburb.id,
      geometry: suburb.geometry,
      properties: {
        ...suburb,
      },
    })),
  }), [suburbs]);

  const handleLoad = useCallback(() => {
    const map = mapRef.current;
    if (!map) return;

    // Add navigation styles
    const navControl = map.getDocument().getElementsByClassName('mapboxgl-ctrl-group')[0];
    if (navControl) {
      navControl.classList.add('rounded-lg');
    }
  }, []);

  const handleMouseMove = useCallback((e: any) => {
    const suburb = e.features && e.features[0];
    if (suburb) {
      setHoveredSuburb(suburb.properties as SuburbFeature);
      setCursor('pointer');
    } else {
      setHoveredSuburb(null);
      setCursor('grab');
    }
  }, []);

  const handleClick = useCallback((e: any) => {
    const suburb = e.features && e.features[0];
    if (suburb && onSuburbClick) {
      const props = suburb.properties as SuburbFeature;
      setSelectedSuburb(props);
      onSuburbClick(props);
    }
  }, [onSuburbClick]);

  const layerConfig = React.useMemo(() => {
    const colorProperty = selectedLayer === 'vacancy'
      ? 'vacancy_rate'
      : selectedLayer === 'forecast'
      ? 'forecast_3m'
      : 'affordability_score';

    const colors = colorScales[selectedLayer];

    return {
      id: `suburbs-${selectedLayer}`,
      type: 'fill' as const,
      paint: {
        'fill-color': {
          property: colorProperty,
          stops: colors,
        },
        'fill-opacity': [
          'case',
          ['boolean', ['feature-state', 'hovered'], false],
          0.8,
          0.6,
        ],
      },
    };
  }, [selectedLayer]);

  return (
    <div className={cn('relative w-full h-full', className)}>
      {/* Layer Control */}
      <Card className="absolute top-4 left-14 z-10 bg-card/95 backdrop-blur shadow-lg">
        <CardContent className="p-3">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-muted-foreground" />
            <select
              value={selectedLayer}
              onChange={(e) => setSelectedLayer(e.target.value as any)}
              className="bg-transparent text-sm font-medium focus:outline-none cursor-pointer"
            >
              <option value="vacancy">Vacancy Rate</option>
              <option value="forecast">Rent Forecast</option>
              <option value="affordability">Affordability</option>
            </select>
          </div>
        </CardContent>
      </Card>

      {/* Legend */}
      <Card className="absolute bottom-6 left-14 z-10 bg-card/95 backdrop-blur shadow-lg">
        <CardContent className="p-3">
          <div className="flex items-center gap-1 text-xs">
            <span className="text-muted-foreground">Low</span>
            <div className="flex h-3 w-32 rounded overflow-hidden">
              {colorScales[selectedLayer].map(([_, color], i) => (
                <div
                  key={i}
                  className="flex-1"
                  style={{ backgroundColor: color as string }}
                />
              ))}
            </div>
            <span className="text-muted-foreground">High</span>
          </div>
        </CardContent>
      </Card>

      {/* Hover Info */}
      {hoveredSuburb && !selectedSuburb && (
        <Card className="absolute top-4 right-4 z-10 bg-card/95 backdrop-blur shadow-lg max-w-xs">
          <CardContent className="p-4">
            <div className="flex items-start gap-3">
              <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center">
                <MapPin className="h-5 w-5 text-primary" />
              </div>
              <div className="flex-1 min-w-0">
                <h4 className="font-semibold truncate">{hoveredSuburb.name}</h4>
                <p className="text-sm text-muted-foreground">
                  {hoveredSuburb.state} {hoveredSuburb.postcode}
                </p>
                <div className="mt-2 space-y-1">
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Median Rent:</span>
                    <span className="font-medium">{formatCurrency(hoveredSuburb.current_median_rent)}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Vacancy Rate:</span>
                    <span className="font-medium">{hoveredSuburb.vacancy_rate.toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Forecast (3m):</span>
                    <span className={`font-medium ${hoveredSuburb.forecast_3m >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                      {hoveredSuburb.forecast_3m >= 0 ? '+' : ''}{hoveredSuburb.forecast_3m.toFixed(1)}%
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <Map
        ref={mapRef}
        {...viewState}
        onMove={(evt) => setViewState(evt.viewState)}
        onLoad={handleLoad}
        mapboxAccessToken={MAPBOX_TOKEN}
        mapStyle="mapbox://styles/mapbox/light-v11"
        style={{ width: '100%', height: '100%' }}
        cursor={cursor}
        interactiveLayerIds={[layerConfig.id]}
        onMouseMove={handleMouseMove}
        onClick={handleClick}
      >
        <Source id="suburbs-data" type="geojson" data={geojsonData}>
          <Layer {...layerConfig} />
          <Layer
            id="suburbs-outline"
            type="line"
            paint={{
              'line-color': '#ffffff',
              'line-width': 2,
              'line-opacity': 0.5,
            }}
          />
        </Source>

        {/* Center marker for selected location */}
        {center && (
          <Marker
            latitude={center.lat}
            longitude={center.lng}
            anchor="bottom"
          >
            <div className="h-8 w-8 rounded-full bg-primary border-2 border-white shadow-lg flex items-center justify-center">
              <MapPin className="h-4 w-4 text-white" />
            </div>
          </Marker>
        )}

        <NavigationControl position="top-left" />
        <FullscreenControl position="top-left" />
        <ScaleControl position="bottom-left" maxWidth={100} unit="metric" />
        <GeolocateControl
          position="top-left"
          trackUserLocation
          showUserHeading
        />
      </Map>

      {/* Selected Suburb Popup */}
      {selectedSuburb && (
        <Popup
          latitude={selectedSuburb.geometry.coordinates[0][0][1]}
          longitude={selectedSuburb.geometry.coordinates[0][0][0]}
          anchor="top"
          onClose={() => setSelectedSuburb(null)}
          closeOnClick={false}
          className="rental-popup"
        >
          <Card className="border-0 shadow-none">
            <CardContent className="p-4">
              <h4 className="font-semibold text-lg">{selectedSuburb.name}</h4>
              <p className="text-sm text-muted-foreground mb-3">
                {selectedSuburb.state} {selectedSuburb.postcode}
              </p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Median Rent:</span>
                  <span className="font-semibold">{formatCurrency(selectedSuburb.current_median_rent)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Affordability:</span>
                  <span className="font-semibold">{selectedSuburb.affordability_score}/100</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Vacancy Rate:</span>
                  <span className="font-semibold">{selectedSuburb.vacancy_rate.toFixed(1)}%</span>
                </div>
                <div className="pt-2 border-t">
                  <Button
                    size="sm"
                    className="w-full"
                    onClick={() => {
                      if (onSuburbClick) {
                        onSuburbClick(selectedSuburb);
                        setSelectedSuburb(null);
                      }
                    }}
                  >
                    View Details
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </Popup>
      )}
    </div>
  );
}

export default MapView;
