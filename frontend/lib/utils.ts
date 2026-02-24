import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(amount: number, currency: string = 'AUD'): string {
  return new Intl.NumberFormat('en-AU', {
    style: 'currency',
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatPercentage(value: number): string {
  return `${value >= 0 ? '+' : ''}${value.toFixed(1)}%`;
}

export function formatDate(date: Date | string): string {
  const d = typeof date === 'string' ? new Date(date) : date;
  return new Intl.DateFormat('en-AU', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(d);
}

export function getAffordabilityColor(score: number): string {
  if (score >= 80) return 'bg-emerald-500';
  if (score >= 60) return 'bg-teal-500';
  if (score >= 40) return 'bg-yellow-500';
  if (score >= 20) return 'bg-orange-500';
  return 'bg-red-500';
}

export function getAffordabilityLabel(score: number): string {
  if (score >= 80) return 'Very Affordable';
  if (score >= 60) return 'Affordable';
  if (score >= 40) return 'Moderate';
  if (score >= 20) return 'Expensive';
  return 'Very Expensive';
}

export function getVacancyColor(rate: number): string {
  if (rate >= 5) return 'bg-emerald-500';
  if (rate >= 3) return 'bg-teal-500';
  if (rate >= 2) return 'bg-yellow-500';
  if (rate >= 1) return 'bg-orange-500';
  return 'bg-red-500';
}
