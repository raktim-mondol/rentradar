'use client';

import React, { useMemo } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Area,
  AreaChart,
} from 'recharts';
import { cn, formatCurrency } from '@/lib/utils';

interface ForecastData {
  month: string;
  current: number;
  forecast: number;
  lower?: number;
  upper?: number;
}

interface ForecastChartProps {
  currentRent: number;
  forecast3m: number;
  forecast6m: number;
  className?: string;
}

export function ForecastChart({
  currentRent,
  forecast3m,
  forecast6m,
  className,
}: ForecastChartProps) {
  const data = useMemo(() => {
    const now = new Date();
    const months = ['Current'];

    for (let i = 1; i <= 6; i++) {
      const date = new Date(now);
      date.setMonth(now.getMonth() + i);
      months.push(
        date.toLocaleDateString('en-AU', { month: 'short', year: '2-digit' })
      );
    }

    // Calculate forecast values with confidence intervals
    const confidence = 0.05; // 5% confidence interval

    return [
      {
        month: months[0],
        current: currentRent,
        forecast: currentRent,
        lower: currentRent * (1 - confidence),
        upper: currentRent * (1 + confidence),
      },
      {
        month: months[1],
        current: null,
        forecast: currentRent * (1 + (forecast3m / 3 / 100)),
        lower: currentRent * (1 + (forecast3m / 3 / 100)) * (1 - confidence),
        upper: currentRent * (1 + (forecast3m / 3 / 100)) * (1 + confidence),
      },
      {
        month: months[2],
        current: null,
        forecast: currentRent * (1 + (forecast3m * 2 / 3 / 100)),
        lower: currentRent * (1 + (forecast3m * 2 / 3 / 100)) * (1 - confidence),
        upper: currentRent * (1 + (forecast3m * 2 / 3 / 100)) * (1 + confidence),
      },
      {
        month: months[3],
        current: null,
        forecast: currentRent * (1 + (forecast3m / 100)),
        lower: currentRent * (1 + (forecast3m / 100)) * (1 - confidence),
        upper: currentRent * (1 + (forecast3m / 100)) * (1 + confidence),
      },
      {
        month: months[4],
        current: null,
        forecast: currentRent * (1 + ((forecast3m + (forecast6m - forecast3m) * 0.33) / 100)),
        lower: currentRent * (1 + ((forecast3m + (forecast6m - forecast3m) * 0.33) / 100)) * (1 - confidence * 1.5),
        upper: currentRent * (1 + ((forecast3m + (forecast6m - forecast3m) * 0.33) / 100)) * (1 + confidence * 1.5),
      },
      {
        month: months[5],
        current: null,
        forecast: currentRent * (1 + ((forecast3m + (forecast6m - forecast3m) * 0.67) / 100)),
        lower: currentRent * (1 + ((forecast3m + (forecast6m - forecast3m) * 0.67) / 100)) * (1 - confidence * 2),
        upper: currentRent * (1 + ((forecast3m + (forecast6m - forecast3m) * 0.67) / 100)) * (1 + confidence * 2),
      },
      {
        month: months[6],
        current: null,
        forecast: currentRent * (1 + (forecast6m / 100)),
        lower: currentRent * (1 + (forecast6m / 100)) * (1 - confidence * 2.5),
        upper: currentRent * (1 + (forecast6m / 100)) * (1 + confidence * 2.5),
      },
    ];
  }, [currentRent, forecast3m, forecast6m]);

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      return (
        <div className="bg-popover border border-border rounded-lg p-3 shadow-lg">
          <p className="font-medium mb-2">{label}</p>
          {data.current !== null && (
            <p className="text-sm">
              <span className="text-muted-foreground">Current: </span>
              <span className="font-medium">{formatCurrency(data.current)}</span>
            </p>
          )}
          <p className="text-sm">
            <span className="text-muted-foreground">Forecast: </span>
            <span className="font-medium">{formatCurrency(data.forecast)}</span>
          </p>
          <p className="text-xs text-muted-foreground mt-1">
            Range: {formatCurrency(data.lower)} - {formatCurrency(data.upper)}
          </p>
        </div>
      );
    }
    return null;
  };

  const trendColor = forecast6m >= 0 ? 'text-emerald-600' : 'text-red-600';
  const trendIcon = forecast6m >= 0 ? '↑' : '↓';

  return (
    <div className={cn('w-full', className)}>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold">6-Month Rent Forecast</h3>
        <div className={cn('flex items-center gap-1 text-sm font-medium', trendColor)}>
          <span>{trendIcon}</span>
          <span>{Math.abs(forecast6m).toFixed(1)}%</span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={300}>
        <AreaChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="forecastGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="hsl(var(--primary))" stopOpacity={0.3} />
              <stop offset="95%" stopColor="hsl(var(--primary))" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="confidenceGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="hsl(var(--muted))" stopOpacity={0.2} />
              <stop offset="95%" stopColor="hsl(var(--muted))" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
          <XAxis
            dataKey="month"
            className="text-xs"
            stroke="hsl(var(--muted-foreground))"
          />
          <YAxis
            tickFormatter={(value) => `$${(value / 100).toFixed(0)}k`}
            className="text-xs"
            stroke="hsl(var(--muted-foreground))"
          />
          <Tooltip content={<CustomTooltip />} />
          <Legend />
          <Area
            type="monotone"
            dataKey="upper"
            stroke="transparent"
            fill="url(#confidenceGradient)"
            name="Confidence Range"
          />
          <Area
            type="monotone"
            dataKey="lower"
            stroke="transparent"
            fill="url(#confidenceGradient)"
          />
          <Area
            type="monotone"
            dataKey="forecast"
            stroke="hsl(var(--primary))"
            strokeWidth={2}
            fill="url(#forecastGradient)"
            name="Forecasted Rent"
          />
          <Line
            type="monotone"
            dataKey="current"
            stroke="hsl(var(--secondary))"
            strokeWidth={3}
            dot={{ fill: 'hsl(var(--secondary))', r: 4 }}
            activeDot={{ r: 6 }}
            name="Current Rent"
            connectNulls={false}
          />
        </AreaChart>
      </ResponsiveContainer>
      <div className="mt-4 p-3 bg-muted/50 rounded-lg">
        <p className="text-sm text-muted-foreground">
          <span className="font-medium">AI Forecast:</span> Based on historical data,
          market trends, and demographic factors. The shaded area represents the
          confidence interval (likely range of values).
        </p>
      </div>
    </div>
  );
}
