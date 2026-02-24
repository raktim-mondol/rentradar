'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  Calculator,
  Download,
  FileText,
  TrendingUp,
  Home,
  MapPin,
  Settings,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { formatCurrency } from '@/lib/utils';

export default function AppraisalPage() {
  const router = useRouter();
  const [propertyDetails, setPropertyDetails] = useState({
    suburb: '',
    bedrooms: '2',
    bathrooms: '1',
    parking: '1',
    propertyType: 'apartment',
    condition: 'good',
  });
  const [isCalculating, setIsCalculating] = useState(false);
  const [appraisal, setAppraisal] = useState<{
    low: number;
    median: number;
    high: number;
  } | null>(null);

  const handleCalculate = async () => {
    if (!propertyDetails.suburb) {
      return;
    }

    setIsCalculating(true);

    // Simulate API call
    await new Promise((resolve) => setTimeout(resolve, 1500));

    // Mock appraisal result
    const baseRent = 500 + parseInt(propertyDetails.bedrooms) * 100 + parseInt(propertyDetails.bathrooms) * 50;
    setAppraisal({
      low: Math.round(baseRent * 0.9),
      median: baseRent,
      high: Math.round(baseRent * 1.1),
    });

    setIsCalculating(false);
  };

  const handleExportPDF = () => {
    // In production, generate and download PDF
    console.log('Exporting PDF...');
  };

  const handleExportCSV = () => {
    // In production, generate and download CSV
    console.log('Exporting CSV...');
  };

  const comparableListings = [
    {
      address: '123 Crown Street, Surry Hills',
      beds: 2,
      baths: 1,
      parking: 1,
      rent: 720,
      dateListed: '2025-02-15',
      status: 'current',
    },
    {
      address: '456 Devonshire Street, Surry Hills',
      beds: 2,
      baths: 1,
      parking: 1,
      rent: 780,
      dateListed: '2025-02-10',
      status: 'current',
    },
    {
      address: '789 Elizabeth Street, Surry Hills',
      beds: 2,
      baths: 2,
      parking: 2,
      rent: 850,
      dateListed: '2025-02-08',
      status: 'current',
    },
    {
      address: '321 Bourke Street, Surry Hills',
      beds: 2,
      baths: 1,
      parking: 0,
      rent: 680,
      dateListed: '2025-01-28',
      status: 'leased',
    },
    {
      address: '654 Foveaux Street, Surry Hills',
      beds: 2,
      baths: 1,
      parking: 1,
      rent: 710,
      dateListed: '2025-01-20',
      status: 'leased',
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Rental Appraisal</h1>
        <p className="text-muted-foreground">
          Get instant, AI-powered rent estimates for your property
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Property Details Form */}
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Home className="h-5 w-5" />
              Property Details
            </CardTitle>
            <CardDescription>
              Enter information about your property
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="suburb">Suburb</Label>
              <div className="relative">
                <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  id="suburb"
                  placeholder="e.g. Surry Hills, NSW"
                  value={propertyDetails.suburb}
                  onChange={(e) => setPropertyDetails({ ...propertyDetails, suburb: e.target.value })}
                  className="pl-9"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-2">
                <Label htmlFor="beds">Beds</Label>
                <Select
                  value={propertyDetails.bedrooms}
                  onValueChange={(value) => setPropertyDetails({ ...propertyDetails, bedrooms: value })}
                >
                  <SelectTrigger id="beds">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {[1, 2, 3, 4, 5].map((n) => (
                      <SelectItem key={n} value={n.toString()}>
                        {n}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="baths">Baths</Label>
                <Select
                  value={propertyDetails.bathrooms}
                  onValueChange={(value) => setPropertyDetails({ ...propertyDetails, bathrooms: value })}
                >
                  <SelectTrigger id="baths">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {[1, 2, 3, 4].map((n) => (
                      <SelectItem key={n} value={n.toString()}>
                        {n}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="parking">Parking</Label>
                <Select
                  value={propertyDetails.parking}
                  onValueChange={(value) => setPropertyDetails({ ...propertyDetails, parking: value })}
                >
                  <SelectTrigger id="parking">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {[0, 1, 2, 3].map((n) => (
                      <SelectItem key={n} value={n.toString()}>
                        {n}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="propertyType">Property Type</Label>
              <Select
                value={propertyDetails.propertyType}
                onValueChange={(value) => setPropertyDetails({ ...propertyDetails, propertyType: value })}
              >
                <SelectTrigger id="propertyType">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="apartment">Apartment</SelectItem>
                  <SelectItem value="unit">Unit</SelectItem>
                  <SelectItem value="townhouse">Townhouse</SelectItem>
                  <SelectItem value="house">House</SelectItem>
                  <SelectItem value="studio">Studio</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="condition">Condition</Label>
              <Select
                value={propertyDetails.condition}
                onValueChange={(value) => setPropertyDetails({ ...propertyDetails, condition: value })}
              >
                <SelectTrigger id="condition">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="excellent">Excellent</SelectItem>
                  <SelectItem value="good">Good</SelectItem>
                  <SelectItem value="fair">Fair</SelectItem>
                  <SelectItem value="needs_work">Needs Work</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <Button
              className="w-full"
              onClick={handleCalculate}
              disabled={!propertyDetails.suburb || isCalculating}
            >
              <Calculator className="mr-2 h-4 w-4" />
              {isCalculating ? 'Calculating...' : 'Calculate Appraisal'}
            </Button>
          </CardContent>
        </Card>

        {/* Results */}
        <div className="lg:col-span-2 space-y-6">
          {!appraisal ? (
            <Card className="flex flex-col items-center justify-center py-16">
              <Calculator className="h-16 w-16 text-muted-foreground mb-4" />
              <h3 className="text-lg font-semibold mb-2">No Appraisal Yet</h3>
              <p className="text-muted-foreground text-center max-w-sm">
                Enter your property details and click calculate to get an instant rental estimate
              </p>
            </Card>
          ) : (
            <>
              {/* Appraisal Results */}
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle>Rental Estimate</CardTitle>
                      <CardDescription>
                        Based on current market data in {propertyDetails.suburb}
                      </CardDescription>
                    </div>
                    <Badge className="bg-emerald-500">AI-Powered</Badge>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="grid gap-6 md:grid-cols-3">
                    <div className="text-center p-4 rounded-lg bg-muted/50">
                      <p className="text-sm text-muted-foreground mb-1">Low Estimate</p>
                      <p className="text-2xl font-bold">{formatCurrency(appraisal.low)}</p>
                      <p className="text-xs text-muted-foreground">per week</p>
                    </div>
                    <div className="text-center p-4 rounded-lg bg-primary/10 border-2 border-primary">
                      <p className="text-sm text-muted-foreground mb-1">Median Estimate</p>
                      <p className="text-3xl font-bold text-primary">{formatCurrency(appraisal.median)}</p>
                      <p className="text-xs text-muted-foreground">per week</p>
                      <Badge className="mt-2">Recommended</Badge>
                    </div>
                    <div className="text-center p-4 rounded-lg bg-muted/50">
                      <p className="text-sm text-muted-foreground mb-1">High Estimate</p>
                      <p className="text-2xl font-bold">{formatCurrency(appraisal.high)}</p>
                      <p className="text-xs text-muted-foreground">per week</p>
                    </div>
                  </div>

                  <Separator className="my-6" />

                  <div className="flex flex-wrap gap-3">
                    <Button onClick={handleExportPDF} variant="default">
                      <FileText className="mr-2 h-4 w-4" />
                      Export PDF Report
                    </Button>
                    <Button onClick={handleExportCSV} variant="outline">
                      <Download className="mr-2 h-4 w-4" />
                      Export CSV
                    </Button>
                  </div>
                </CardContent>
              </Card>

              {/* Market Insights */}
              <Card>
                <CardHeader>
                  <CardTitle>Market Insights</CardTitle>
                  <CardDescription>
                    Key metrics for {propertyDetails.suburb}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="grid gap-4 md:grid-cols-4">
                    <div>
                      <p className="text-sm text-muted-foreground">Median Rent</p>
                      <p className="text-lg font-semibold">{formatCurrency(appraisal.median)}/wk</p>
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">Vacancy Rate</p>
                      <p className="text-lg font-semibold">2.1%</p>
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">Days on Market</p>
                      <p className="text-lg font-semibold">18 days</p>
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">3M Forecast</p>
                      <p className="text-lg font-semibold text-emerald-600">+2.5%</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </>
          )}

          {/* Comparable Listings */}
          <Card>
            <CardHeader>
              <CardTitle>Comparable Listings</CardTitle>
              <CardDescription>
                Similar properties currently on the market
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {comparableListings.map((listing, index) => (
                  <div
                    key={index}
                    className="flex items-center justify-between p-4 rounded-lg border hover:bg-accent/50 transition-colors"
                  >
                    <div className="flex-1">
                      <h4 className="font-medium">{listing.address}</h4>
                      <p className="text-sm text-muted-foreground">
                        {listing.beds} bed • {listing.baths} bath • {listing.parking} parking
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold">{formatCurrency(listing.rent)}/wk</p>
                      <Badge
                        variant={listing.status === 'current' ? 'default' : 'outline'}
                        className="text-xs"
                      >
                        {listing.status === 'current' ? 'Current' : 'Leased'}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
