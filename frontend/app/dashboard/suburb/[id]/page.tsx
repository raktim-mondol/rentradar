'use client';

import { useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  MapPin,
  TrendingUp,
  TrendingDown,
  Bell,
  Heart,
  Share2,
  Download,
  Users,
  Calendar,
  Building,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ForecastChart } from '@/components/charts/ForecastChart';
import { GaugeChart } from '@/components/charts/GaugeChart';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useAppStore } from '@/lib/store';
import { formatCurrency, formatPercentage, getAffordabilityLabel, formatDate } from '@/lib/utils';

// Mock suburb data
const mockSuburbData: Record<string, any> = {
  '1': {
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
    demographics: {
      population: 15000,
      median_age: 32,
      median_income: 1850,
      transport_access_score: 85,
    },
    market_insights: {
      days_on_market: 18,
      total_listings: 145,
      rental_yield: 3.8,
    },
    comparable_listings: [
      { address: '123 Crown Street', beds: 2, baths: 1, rent: 720, distance: '0.2km' },
      { address: '456 Devonshire Street', beds: 2, baths: 1, rent: 780, distance: '0.4km' },
      { address: '789 Elizabeth Street', beds: 2, baths: 2, rent: 820, distance: '0.6km' },
    ],
  },
};

export default function SuburbDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { user, addNotification } = useAppStore();
  const [isAlertDialogOpen, setIsAlertDialogOpen] = useState(false);
  const [isSaved, setIsSaved] = useState(false);

  const suburbId = params.id as string;
  const suburb = mockSuburbData[suburbId];

  if (!suburb) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <MapPin className="h-16 w-16 text-muted-foreground mb-4" />
        <h2 className="text-xl font-semibold mb-2">Suburb Not Found</h2>
        <p className="text-muted-foreground mb-4">The suburb you're looking for doesn't exist.</p>
        <Button onClick={() => router.push('/dashboard')}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Dashboard
        </Button>
      </div>
    );
  }

  const handleSaveToggle = () => {
    setIsSaved(!isSaved);
    addNotification({
      type: 'success',
      message: isSaved
        ? `Removed ${suburb.name} from saved suburbs`
        : `Added ${suburb.name} to saved suburbs`,
    });
  };

  const handleSetAlert = () => {
    setIsAlertDialogOpen(false);
    addNotification({
      type: 'success',
      message: `Alert created for ${suburb.name}`,
    });
  };

  const handleShare = () => {
    navigator.clipboard.writeText(window.location.href);
    addNotification({
      type: 'info',
      message: 'Link copied to clipboard',
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => router.push('/dashboard')}
        >
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <h1 className="text-3xl font-bold tracking-tight">{suburb.name}</h1>
            <Badge variant="outline" className="text-xs">
              {suburb.state}
            </Badge>
          </div>
          <p className="text-muted-foreground">
            {suburb.postcode} • {formatCurrency(suburb.current_median_rent)}/wk median rent
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="icon" onClick={handleShare}>
            <Share2 className="h-4 w-4" />
          </Button>
          <Button
            variant={isSaved ? 'default' : 'outline'}
            size="icon"
            onClick={handleSaveToggle}
          >
            <Heart className={`h-4 w-4 ${isSaved ? 'fill-current' : ''}`} />
          </Button>
          <Dialog open={isAlertDialogOpen} onOpenChange={setIsAlertDialogOpen}>
            <DialogTrigger asChild>
              <Button>
                <Bell className="mr-2 h-4 w-4" />
                Set Alert
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create Alert for {suburb.name}</DialogTitle>
                <DialogDescription>
                  Get notified when market conditions meet your criteria
                </DialogDescription>
              </DialogHeader>
              <div className="space-y-4 py-4">
                <div className="space-y-2">
                  <Label htmlFor="alert-type">Alert Type</Label>
                  <select
                    id="alert-type"
                    className="w-full h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
                  >
                    <option value="price_below">Price Below</option>
                    <option value="price_above">Price Above</option>
                    <option value="vacancy_above">Vacancy Above</option>
                    <option value="forecast_above">High Forecast Growth</option>
                  </select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="threshold">Threshold Value</Label>
                  <Input id="threshold" type="number" placeholder="Enter value" />
                </div>
              </div>
              <DialogFooter>
                <Button variant="outline" onClick={() => setIsAlertDialogOpen(false)}>
                  Cancel
                </Button>
                <Button onClick={handleSetAlert}>Create Alert</Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Median Rent</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatCurrency(suburb.current_median_rent)}</div>
            <p className="text-xs text-muted-foreground">per week</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Vacancy Rate</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{suburb.vacancy_rate.toFixed(1)}%</div>
            <p className="text-xs text-muted-foreground">
              {suburb.vacancy_rate < 2 ? 'Tight market' : suburb.vacancy_rate > 4 ? 'High availability' : 'Balanced'}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">3M Forecast</CardTitle>
          </CardHeader>
          <CardContent>
            <div className={`flex items-center gap-1 text-2xl font-bold ${suburb.forecast_3m >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
              {suburb.forecast_3m >= 0 ? <TrendingUp className="h-5 w-5" /> : <TrendingDown className="h-5 w-5" />}
              {formatPercentage(suburb.forecast_3m)}
            </div>
            <p className="text-xs text-muted-foreground">predicted change</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">6M Forecast</CardTitle>
          </CardHeader>
          <CardContent>
            <div className={`flex items-center gap-1 text-2xl font-bold ${suburb.forecast_6m >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
              {suburb.forecast_6m >= 0 ? <TrendingUp className="h-5 w-5" /> : <TrendingDown className="h-5 w-5" />}
              {formatPercentage(suburb.forecast_6m)}
            </div>
            <p className="text-xs text-muted-foreground">predicted change</p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content */}
      <Tabs defaultValue="overview" className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="forecast">Forecast</TabsTrigger>
          <TabsTrigger value="demographics">Demographics</TabsTrigger>
          <TabsTrigger value="comparable">Comparable Listings</TabsTrigger>
          {user?.role === 'landlord' && <TabsTrigger value="appraisal">Appraisal</TabsTrigger>}
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <div className="grid gap-6 lg:grid-cols-3">
            {/* Affordability Gauge */}
            <Card>
              <CardHeader>
                <CardTitle>Affordability Score</CardTitle>
                <CardDescription>Based on local income</CardDescription>
              </CardHeader>
              <CardContent>
                <GaugeChart value={suburb.affordability_score} size="lg" />
              </CardContent>
            </Card>

            {/* Market Insights */}
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Market Insights</CardTitle>
                <CardDescription>Key metrics for {suburb.name}</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
                  <div>
                    <p className="text-sm text-muted-foreground">Days on Market</p>
                    <p className="text-2xl font-bold">{suburb.market_insights.days_on_market}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Active Listings</p>
                    <p className="text-2xl font-bold">{suburb.market_insights.total_listings}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Rental Yield</p>
                    <p className="text-2xl font-bold">{suburb.market_insights.rental_yield}%</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Transport Score</p>
                    <p className="text-2xl font-bold">{suburb.demographics.transport_access_score}/100</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* AI Summary */}
          <Card>
            <CardHeader>
              <CardTitle>AI Market Summary</CardTitle>
              <CardDescription>Generated by GPT-4o</CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-muted-foreground leading-relaxed">
                {suburb.name} shows a {suburb.forecast_6m > 0 ? 'positive' : 'negative'} rental outlook
                with a projected {formatPercentage(Math.abs(suburb.forecast_6m))} {suburb.forecast_6m > 0 ? 'increase' : 'decrease'} in
                median rents over the next 6 months. The current vacancy rate of {suburb.vacancy_rate}% indicates a{' '}
                {suburb.vacancy_rate < 2 ? 'tight' : suburb.vacancy_rate > 4 ? 'loose' : 'balanced'} market.
                With an affordability score of {suburb.affordability_score}/100, the suburb is{' '}
                {getAffordabilityLabel(suburb.affordability_score).toLowerCase()} relative to local incomes.
                {suburb.demographics.median_age < 35 ? ' The area attracts young professionals,' : ' The area has a mix of residents,'}
                supported by excellent public transport options.
              </p>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="forecast">
          <Card>
            <CardHeader>
              <CardTitle>6-Month Rent Forecast</CardTitle>
              <CardDescription>
                AI-powered prediction based on historical data and market trends
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ForecastChart
                currentRent={suburb.current_median_rent}
                forecast3m={suburb.forecast_3m}
                forecast6m={suburb.forecast_6m}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="demographics">
          <Card>
            <CardHeader>
              <CardTitle>Demographic Profile</CardTitle>
              <CardDescription>Australian Bureau of Statistics data</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                <div className="flex items-center gap-4 p-4 rounded-lg bg-muted/50">
                  <div className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center">
                    <Users className="h-6 w-6 text-primary" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Population</p>
                    <p className="text-xl font-bold">{suburb.demographics.population.toLocaleString()}</p>
                  </div>
                </div>
                <div className="flex items-center gap-4 p-4 rounded-lg bg-muted/50">
                  <div className="h-12 w-12 rounded-full bg-secondary/10 flex items-center justify-center">
                    <Calendar className="h-6 w-6 text-secondary" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Median Age</p>
                    <p className="text-xl font-bold">{suburb.demographics.median_age} years</p>
                  </div>
                </div>
                <div className="flex items-center gap-4 p-4 rounded-lg bg-muted/50">
                  <div className="h-12 w-12 rounded-full bg-accent/10 flex items-center justify-center">
                    <TrendingUp className="h-6 w-6 text-accent" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Median Income</p>
                    <p className="text-xl font-bold">{formatCurrency(suburb.demographics.median_income)}/wk</p>
                  </div>
                </div>
                <div className="flex items-center gap-4 p-4 rounded-lg bg-muted/50">
                  <div className="h-12 w-12 rounded-full bg-muted flex items-center justify-center">
                    <Building className="h-6 w-6" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Transport Access</p>
                    <p className="text-xl font-bold">{suburb.demographics.transport_access_score}/100</p>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="comparable">
          <Card>
            <CardHeader>
              <CardTitle>Comparable Listings</CardTitle>
              <CardDescription>Similar properties currently on the market</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {suburb.comparable_listings.map((listing: any, index: number) => (
                  <div
                    key={index}
                    className="flex items-center justify-between p-4 rounded-lg border hover:bg-accent/50 transition-colors"
                  >
                    <div className="flex-1">
                      <h4 className="font-medium">{listing.address}</h4>
                      <p className="text-sm text-muted-foreground">
                        {listing.beds} bed • {listing.baths} bath • {listing.distance} away
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-bold">{formatCurrency(listing.rent)}/wk</p>
                      <p className="text-xs text-muted-foreground">
                        {listing.rent < suburb.current_median_rent ? 'Below median' : 'Above median'}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {user?.role === 'landlord' && (
          <TabsContent value="appraisal">
            <Card>
              <CardHeader>
                <CardTitle>Rental Appraisal</CardTitle>
                <CardDescription>Get an instant estimate for your property</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <div className="grid gap-4 md:grid-cols-3">
                    <div className="space-y-2">
                      <Label htmlFor="beds">Bedrooms</Label>
                      <Input id="beds" type="number" placeholder="2" />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="baths">Bathrooms</Label>
                      <Input id="baths" type="number" placeholder="1" />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="parking">Parking</Label>
                      <Input id="parking" type="number" placeholder="1" />
                    </div>
                  </div>
                  <Button className="w-full md:w-auto">
                    <TrendingUp className="mr-2 h-4 w-4" />
                    Calculate Appraisal
                  </Button>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}
