'use client';

import { useState } from 'react';
import { Plus, Bell, BellOff, Edit, Trash2, Check, X } from 'lucide-react';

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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';

// Mock alert data
const mockAlerts = [
  {
    id: '1',
    suburb_id: '1',
    suburb_name: 'Surry Hills',
    suburb_state: 'NSW',
    alert_type: 'price_below' as const,
    threshold_value: 700,
    notification_channels: ['email' as const, 'push' as const],
    is_active: true,
    created_at: '2025-01-15',
  },
  {
    id: '2',
    suburb_id: '2',
    suburb_name: 'Brunswick',
    suburb_state: 'VIC',
    alert_type: 'vacancy_above' as const,
    threshold_value: 4,
    notification_channels: ['email' as const],
    is_active: true,
    created_at: '2025-01-10',
  },
  {
    id: '3',
    suburb_id: '3',
    suburb_name: 'West End',
    suburb_state: 'QLD',
    alert_type: 'forecast_above' as const,
    threshold_value: 5,
    notification_channels: ['in_app' as const, 'email' as const],
    is_active: false,
    created_at: '2025-01-05',
  },
];

const mockHistory = [
  {
    id: '1',
    alert_id: '1',
    suburb_name: 'Surry Hills',
    triggered_at: '2025-02-20T10:30:00',
    value: 695,
    message: 'Rent dropped below $700 - now at $695/week',
  },
  {
    id: '2',
    alert_id: '2',
    suburb_name: 'Brunswick',
    triggered_at: '2025-02-18T14:15:00',
    value: 4.2,
    message: 'Vacancy rate increased to 4.2%, above your 4% threshold',
  },
];

const ALERT_TYPES = [
  { value: 'price_below', label: 'Price Below', description: 'Alert when rent falls below' },
  { value: 'price_above', label: 'Price Above', description: 'Alert when rent rises above' },
  { value: 'vacancy_below', label: 'Vacancy Below', description: 'Alert when vacancy falls below' },
  { value: 'vacancy_above', label: 'Vacancy Above', description: 'Alert when vacancy rises above' },
  { value: 'forecast_above', label: 'Forecast Above', description: 'Alert when forecast exceeds' },
];

const getAlertTypeLabel = (type: string) => {
  return ALERT_TYPES.find((t) => t.value === type)?.label || type;
};

const getThresholdUnit = (type: string) => {
  if (type.includes('price')) return '$';
  if (type.includes('vacancy')) return '%';
  return '%';
};

export default function AlertsPage() {
  const [alerts, setAlerts] = useState(mockAlerts);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [newAlert, setNewAlert] = useState({
    suburb_name: '',
    alert_type: 'price_below',
    threshold_value: '',
    notification_channels: ['email'] as ('email' | 'push' | 'sms' | 'in_app')[],
  });

  const handleToggleAlert = (id: string) => {
    setAlerts(alerts.map((a) =>
      a.id === id ? { ...a, is_active: !a.is_active } : a
    ));
  };

  const handleDeleteAlert = (id: string) => {
    setAlerts(alerts.filter((a) => a.id !== id));
  };

  const handleCreateAlert = () => {
    const alert = {
      id: Date.now().toString(),
      suburb_id: 'temp',
      suburb_name: newAlert.suburb_name,
      suburb_state: 'NSW',
      alert_type: newAlert.alert_type as any,
      threshold_value: parseFloat(newAlert.threshold_value),
      notification_channels: newAlert.notification_channels,
      is_active: true,
      created_at: new Date().toISOString().split('T')[0],
    };
    setAlerts([alert, ...alerts]);
    setIsCreateDialogOpen(false);
    setNewAlert({
      suburb_name: '',
      alert_type: 'price_below',
      threshold_value: '',
      notification_channels: ['email'],
    });
  };

  const toggleNotificationChannel = (channel: 'email' | 'push' | 'sms' | 'in_app') => {
    setNewAlert({
      ...newAlert,
      notification_channels: newAlert.notification_channels.includes(channel)
        ? newAlert.notification_channels.filter((c) => c !== channel)
        : [...newAlert.notification_channels, channel],
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Alerts</h1>
          <p className="text-muted-foreground">
            Manage your alerts and stay ahead of market changes
          </p>
        </div>
        <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              New Alert
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Create New Alert</DialogTitle>
              <DialogDescription>
                Set up a notification for when market conditions meet your criteria
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label htmlFor="suburb">Suburb</Label>
                <Input
                  id="suburb"
                  placeholder="e.g. Surry Hills, Brunswick"
                  value={newAlert.suburb_name}
                  onChange={(e) => setNewAlert({ ...newAlert, suburb_name: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="alert-type">Alert Type</Label>
                <Select
                  value={newAlert.alert_type}
                  onValueChange={(value) => setNewAlert({ ...newAlert, alert_type: value })}
                >
                  <SelectTrigger id="alert-type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {ALERT_TYPES.map((type) => (
                      <SelectItem key={type.value} value={type.value}>
                        <div>
                          <div className="font-medium">{type.label}</div>
                          <div className="text-xs text-muted-foreground">{type.description}</div>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="threshold">
                  Threshold Value ({getThresholdUnit(newAlert.alert_type)})
                </Label>
                <Input
                  id="threshold"
                  type="number"
                  placeholder="Enter value"
                  value={newAlert.threshold_value}
                  onChange={(e) => setNewAlert({ ...newAlert, threshold_value: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label>Notification Channels</Label>
                <div className="flex flex-wrap gap-2">
                  {['email', 'push', 'in_app'].map((channel) => (
                    <Button
                      key={channel}
                      type="button"
                      variant={newAlert.notification_channels.includes(channel as any) ? 'default' : 'outline'}
                      size="sm"
                      onClick={() => toggleNotificationChannel(channel as any)}
                    >
                      {channel === 'in_app' ? 'App' : channel}
                      {newAlert.notification_channels.includes(channel as any) && (
                        <Check className="ml-1 h-3 w-3" />
                      )}
                    </Button>
                  ))}
                </div>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setIsCreateDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={handleCreateAlert}>Create Alert</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      {/* Main Content */}
      <Tabs defaultValue="active" className="space-y-4">
        <TabsList>
          <TabsTrigger value="active">
            Active Alerts ({alerts.filter((a) => a.is_active).length})
          </TabsTrigger>
          <TabsTrigger value="history">
            Alert History ({mockHistory.length})
          </TabsTrigger>
        </TabsList>

        <TabsContent value="active" className="space-y-4">
          {alerts.filter((a) => a.is_active).length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-12">
                <Bell className="h-16 w-16 text-muted-foreground mb-4" />
                <h3 className="text-lg font-medium mb-2">No active alerts</h3>
                <p className="text-muted-foreground text-center mb-4">
                  Create an alert to get notified when market conditions change
                </p>
                <Button onClick={() => setIsCreateDialogOpen(true)}>
                  <Plus className="mr-2 h-4 w-4" />
                  Create Your First Alert
                </Button>
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {alerts
                .filter((a) => a.is_active)
                .map((alert) => (
                  <Card key={alert.id}>
                    <CardHeader className="pb-3">
                      <div className="flex items-start justify-between">
                        <div>
                          <CardTitle className="text-lg">{alert.suburb_name}</CardTitle>
                          <CardDescription>
                            {alert.suburb_state} • {getAlertTypeLabel(alert.alert_type)}
                          </CardDescription>
                        </div>
                        <div className="h-2 w-2 rounded-full bg-emerald-500" />
                      </div>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-3">
                        <div className="flex items-baseline justify-between">
                          <span className="text-sm text-muted-foreground">Threshold:</span>
                          <span className="font-semibold text-lg">
                            {getThresholdUnit(alert.alert_type)}
                            {alert.threshold_value}
                            {alert.alert_type.includes('price') ? '/wk' : ''}
                          </span>
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {alert.notification_channels.map((channel) => (
                            <span
                              key={channel}
                              className="px-2 py-1 bg-muted rounded text-xs"
                            >
                              {channel === 'in_app' ? 'App' : channel}
                            </span>
                          ))}
                        </div>
                        <div className="flex gap-2 pt-2">
                          <Button
                            variant="outline"
                            size="sm"
                            className="flex-1"
                            onClick={() => handleToggleAlert(alert.id)}
                          >
                            <BellOff className="mr-1 h-3 w-3" />
                            Pause
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            className="flex-1"
                          >
                            <Edit className="mr-1 h-3 w-3" />
                            Edit
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleDeleteAlert(alert.id)}
                          >
                            <Trash2 className="h-3 w-3" />
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="history" className="space-y-4">
          {mockHistory.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center">
                <p className="text-muted-foreground">No alert history yet</p>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {mockHistory.map((event) => (
                <Card key={event.id}>
                  <CardContent className="py-4">
                    <div className="flex items-start gap-4">
                      <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center flex-shrink-0">
                        <Bell className="h-5 w-5 text-primary" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <h4 className="font-medium">{event.suburb_name}</h4>
                            <p className="text-sm text-muted-foreground mt-1">
                              {event.message}
                            </p>
                          </div>
                          <div className="text-right text-sm text-muted-foreground">
                            {new Date(event.triggered_at).toLocaleDateString('en-AU', {
                              day: 'numeric',
                              month: 'short',
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </div>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
