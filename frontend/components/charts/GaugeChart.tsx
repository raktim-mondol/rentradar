'use client';

import React from 'react';
import { cn, getAffordabilityColor, getAffordabilityLabel } from '@/lib/utils';

interface GaugeChartProps {
  value: number;
  max?: number;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

export function GaugeChart({
  value,
  max = 100,
  label,
  size = 'md',
  className,
}: GaugeChartProps) {
  const sizeClasses = {
    sm: 'w-24 h-24',
    md: 'w-32 h-32',
    lg: 'w-48 h-48',
  };

  const textSizes = {
    sm: 'text-lg',
    md: 'text-2xl',
    lg: 'text-3xl',
  };

  const percentage = Math.min(Math.max(value / max, 0), 1);
  const angle = percentage * 180;
  const radius = 50;
  const centerX = 50;
  const centerY = 50;

  // Calculate the arc path
  const startAngle = 180;
  const endAngle = startAngle + angle;

  const startAngleRad = (startAngle * Math.PI) / 180;
  const endAngleRad = (endAngle * Math.PI) / 180;

  const startX = centerX + radius * Math.cos(startAngleRad);
  const startY = centerY + radius * Math.sin(startAngleRad);
  const endX = centerX + radius * Math.cos(endAngleRad);
  const endY = centerY + radius * Math.sin(endAngleRad);

  const largeArcFlag = angle > 180 ? 1 : 0;

  const pathData = [
    `M ${startX} ${startY}`,
    `A ${radius} ${radius} 0 ${largeArcFlag} 1 ${endX} ${endY}`,
  ].join(' ');

  const backgroundColor = getAffordabilityColor(value);
  const label = getAffordabilityLabel(value);

  return (
    <div className={cn('flex flex-col items-center gap-2', className)}>
      <div className={cn('relative', sizeClasses[size])}>
        <svg
          viewBox="0 0 100 60"
          className="w-full h-full"
          preserveAspectRatio="xMidYMax meet"
        >
          {/* Background arc */}
          <path
            d="M 0 50 A 50 50 0 0 1 100 50"
            fill="none"
            stroke="hsl(var(--muted))"
            strokeWidth="12"
            strokeLinecap="round"
          />
          {/* Value arc */}
          <path
            d={`M 50 50 L ${startX} ${startY} A 50 50 0 ${largeArcFlag} 1 ${endX} ${endY} Z`}
            fill={backgroundColor.replace('bg-', 'hsl(var(--'))}
            opacity={0.8}
          />
          {/* Arc line */}
          <path
            d={pathData}
            fill="none"
            stroke={backgroundColor.replace('bg-', 'hsl(var(--'))}
            strokeWidth="12"
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute bottom-0 left-1/2 -translate-x-1/2">
          <span className={cn('font-bold', textSizes[size])}>{value}</span>
        </div>
      </div>
      <div className="text-center">
        <p className="text-sm font-medium">{label}</p>
        <p className="text-xs text-muted-foreground">Affordability Score</p>
      </div>
    </div>
  );
}
