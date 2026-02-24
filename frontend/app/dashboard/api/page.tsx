'use client';

import { useState } from 'react';
import { Key, FileText, Copy, Check, Plus, RotateCcw, ExternalLink } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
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
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Separator } from '@/components/ui/separator';

// Mock API key data
const mockApiKeys = [
  {
    id: '1',
    name: 'Production Key',
    prefix: 'rr_pk_live',
    keyPreview: 'rr_pk_live_****************************a3f9',
    tier: 'professional',
    requestsThisMonth: 1234,
    requestLimit: 10000,
    lastUsed: new Date(Date.now() - 2 * 60 * 60 * 1000),
    createdAt: new Date('2025-01-15'),
    isActive: true,
  },
  {
    id: '2',
    name: 'Test Key',
    prefix: 'rr_pk_test',
    keyPreview: 'rr_pk_test_****************************b7x2',
    tier: 'basic',
    requestsThisMonth: 156,
    requestLimit: 1000,
    lastUsed: new Date(Date.now() - 24 * 60 * 60 * 1000),
    createdAt: new Date('2025-02-01'),
    isActive: true,
  },
];

const TIER_LIMITS = {
  basic: { requests: 1000, price: '$29' },
  professional: { requests: 10000, price: '$99' },
  enterprise: { requests: 100000, price: '$499' },
};

export default function ApiIntegrationPage() {
  const [apiKeys, setApiKeys] = useState(mockApiKeys);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [newKeyName, setNewKeyName] = useState('');
  const [newKeyTier, setNewKeyTier] = useState('basic');

  const handleCopyKey = async (keyPreview: string, id: string) => {
    // In production, this would copy the full key
    await navigator.clipboard.writeText(keyPreview);
    setCopiedKey(id);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleCreateKey = () => {
    const newKey = {
      id: Date.now().toString(),
      name: newKeyName || 'New API Key',
      prefix: 'rr_pk_live',
      keyPreview: `rr_pk_live_****************************${Math.random().toString(36).substring(2, 5)}`,
      tier: newKeyTier,
      requestsThisMonth: 0,
      requestLimit: TIER_LIMITS[newKeyTier as keyof typeof TIER_LIMITS].requests,
      lastUsed: null,
      createdAt: new Date(),
      isActive: true,
    };
    setApiKeys([newKey, ...apiKeys]);
    setIsCreateDialogOpen(false);
    setNewKeyName('');
  };

  const handleRotateKey = (id: string) => {
    setApiKeys(
      apiKeys.map((key) =>
        key.id === id
          ? {
              ...key,
              keyPreview: `rr_pk_live_****************************${Math.random().toString(36).substring(2, 5)}`,
            }
          : key
      )
    );
  };

  const handleDeactivateKey = (id: string) => {
    setApiKeys(apiKeys.map((key) => (key.id === id ? { ...key, isActive: false } : key)));
  };

  const handleDeleteKey = (id: string) => {
    setApiKeys(apiKeys.filter((key) => key.id !== id));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">API Integration</h1>
          <p className="text-muted-foreground">
            Manage your API keys and view usage statistics
          </p>
        </div>
        <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              Create API Key
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Create New API Key</DialogTitle>
              <DialogDescription>
                Generate a new API key for accessing RentRadar data
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label htmlFor="key-name">Key Name</Label>
                <Input
                  id="key-name"
                  placeholder="e.g. Production App, Staging Environment"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="key-tier">Rate Limit Tier</Label>
                <select
                  id="key-tier"
                  value={newKeyTier}
                  onChange={(e) => setNewKeyTier(e.target.value)}
                  className="w-full h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
                >
                  {Object.entries(TIER_LIMITS).map(([tier, info]) => (
                    <option key={tier} value={tier}>
                      {tier.charAt(0).toUpperCase() + tier.slice(1)} - {info.price}/mo ({info.requests.toLocaleString()} req/mo)
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setIsCreateDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={handleCreateKey}>Create Key</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      <Tabs defaultValue="keys" className="space-y-4">
        <TabsList>
          <TabsTrigger value="keys">API Keys</TabsTrigger>
          <TabsTrigger value="docs">Documentation</TabsTrigger>
          <TabsTrigger value="webhooks">Webhooks</TabsTrigger>
        </TabsList>

        <TabsContent value="keys" className="space-y-4">
          {apiKeys.length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-16">
                <Key className="h-16 w-16 text-muted-foreground mb-4" />
                <h3 className="text-lg font-semibold mb-2">No API keys yet</h3>
                <p className="text-muted-foreground text-center max-w-sm mb-4">
                  Create an API key to start integrating RentRadar data into your applications
                </p>
                <Button onClick={() => setIsCreateDialogOpen(true)}>
                  <Plus className="mr-2 h-4 w-4" />
                  Create Your First Key
                </Button>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-4">
              {apiKeys.map((apiKey) => {
                const usagePercent = (apiKey.requestsThisMonth / apiKey.requestLimit) * 100;

                return (
                  <Card key={apiKey.id}>
                    <CardHeader>
                      <div className="flex items-start justify-between">
                        <div>
                          <div className="flex items-center gap-2">
                            <CardTitle>{apiKey.name}</CardTitle>
                            <Badge variant={apiKey.isActive ? 'default' : 'secondary'}>
                              {apiKey.isActive ? 'Active' : 'Inactive'}
                            </Badge>
                          </div>
                          <CardDescription>
                            Created {new Date(apiKey.createdAt).toLocaleDateString('en-AU')}
                          </CardDescription>
                        </div>
                        <div className="flex gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleRotateKey(apiKey.id)}
                          >
                            <RotateCcw className="h-3 w-3 mr-1" />
                            Rotate
                          </Button>
                          {apiKey.isActive ? (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleDeactivateKey(apiKey.id)}
                            >
                              Deactivate
                            </Button>
                          ) : (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setApiKeys(apiKeys.map((k) => (k.id === apiKey.id ? { ...k, isActive: true } : k)));
                              }}
                            >
                              Activate
                            </Button>
                          )}
                          <Button
                            variant="outline"
                            size="sm"
                            className="text-destructive"
                            onClick={() => handleDeleteKey(apiKey.id)}
                          >
                            Delete
                          </Button>
                        </div>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="flex items-center justify-between p-3 rounded-lg bg-muted">
                        <code className="text-sm font-mono">{apiKey.keyPreview}</code>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleCopyKey(apiKey.keyPreview, apiKey.id)}
                        >
                          {copiedKey === apiKey.id ? (
                            <>
                              <Check className="h-4 w-4 mr-1" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-4 w-4 mr-1" />
                              Copy
                            </>
                          )}
                        </Button>
                      </div>

                      <div className="grid gap-4 md:grid-cols-3">
                        <div>
                          <p className="text-sm text-muted-foreground">This Month</p>
                          <p className="text-lg font-semibold">
                            {apiKey.requestsThisMonth.toLocaleString()} / {apiKey.requestLimit.toLocaleString()}
                          </p>
                          <div className="h-2 bg-muted rounded-full overflow-hidden mt-1">
                            <div
                              className={`h-full ${usagePercent > 80 ? 'bg-red-500' : usagePercent > 50 ? 'bg-yellow-500' : 'bg-emerald-500'}`}
                              style={{ width: `${Math.min(usagePercent, 100)}%` }}
                            />
                          </div>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground">Rate Limit Tier</p>
                          <p className="text-lg font-semibold capitalize">{apiKey.tier}</p>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground">Last Used</p>
                          <p className="text-lg font-semibold">
                            {apiKey.lastUsed
                              ? new Date(apiKey.lastUsed).toLocaleDateString('en-AU', {
                                  hour: '2-digit',
                                  minute: '2-digit',
                                })
                              : 'Never'}
                          </p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </TabsContent>

        <TabsContent value="docs">
          <Card>
            <CardHeader>
              <CardTitle>API Documentation</CardTitle>
              <CardDescription>
                Quick reference for integrating with RentRadar
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div>
                <h3 className="font-semibold mb-2">Base URL</h3>
                <code className="block p-3 rounded-lg bg-muted text-sm">
                  https://api.rentradar.com.au/v1
                </code>
              </div>

              <div>
                <h3 className="font-semibold mb-2">Authentication</h3>
                <p className="text-sm text-muted-foreground mb-2">
                  Include your API key in the Authorization header:
                </p>
                <code className="block p-3 rounded-lg bg-muted text-sm">
                  Authorization: Bearer YOUR_API_KEY
                </code>
              </div>

              <Separator />

              <div>
                <h3 className="font-semibold mb-2">Endpoints</h3>
                <div className="space-y-3">
                  {[
                    { method: 'GET', path: '/suburbs', desc: 'List all suburbs' },
                    { method: 'GET', path: '/suburbs/:id', desc: 'Get suburb details' },
                    { method: 'GET', path: '/suburbs/:id/forecast', desc: 'Get rent forecast' },
                    { method: 'GET', path '/alerts', desc: 'List alerts' },
                    { method: 'POST', path: '/alerts', desc: 'Create alert' },
                  ].map((endpoint) => (
                    <div key={endpoint.path} className="flex items-center gap-3 p-3 rounded-lg border">
                      <Badge
                        variant={endpoint.method === 'GET' ? 'secondary' : 'default'}
                        className="font-mono"
                      >
                        {endpoint.method}
                      </Badge>
                      <code className="text-sm font-mono flex-1">{endpoint.path}</code>
                      <span className="text-sm text-muted-foreground">{endpoint.desc}</span>
                    </div>
                  ))}
                </div>
              </div>

              <Separator />

              <div className="flex justify-end">
                <Button variant="outline">
                  <ExternalLink className="mr-2 h-4 w-4" />
                  View Full Documentation
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="webhooks">
          <Card>
            <CardHeader>
              <CardTitle>Webhook Configuration</CardTitle>
              <CardDescription>
                Set up webhooks to receive real-time data updates
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-muted-foreground">
                Configure webhooks to receive notifications when suburb data changes, alerts trigger,
                or market conditions shift.
              </p>

              <div className="border-2 border-dashed rounded-lg p-8 text-center">
                <FileText className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
                <h3 className="font-semibold mb-2">No Webhooks Configured</h3>
                <p className="text-sm text-muted-foreground mb-4">
                  Add a webhook endpoint to receive real-time updates
                </p>
                <Button>
                  <Plus className="mr-2 h-4 w-4" />
                  Add Webhook
                </Button>
              </div>

              <Separator />

              <div>
                <h3 className="font-semibold mb-2">Webhook Events</h3>
                <div className="grid gap-2 text-sm">
                  {[
                    'suburb.updated',
                    'suburb.forecast_changed',
                    'alert.triggered',
                    'alert.created',
                    'market.digest_daily',
                  ].map((event) => (
                    <code
                      key={event}
                      className="block p-2 rounded bg-muted font-mono text-xs"
                    >
                      {event}
                    </code>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
