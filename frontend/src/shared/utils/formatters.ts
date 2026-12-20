/**
 * Shared formatting utilities across customer and admin views.
 * Parameterizes locale and empty fallback so call sites keep exact visual formatting.
 */

export function getCurrencySymbol(currency?: string | null): string {
  const code = (currency || 'INR').toUpperCase();
  if (code === 'INR') return '₹';
  if (code === 'USD') return '$';
  if (code === 'EUR') return '€';
  if (code === 'GBP') return '£';
  return `${code} `;
}

export function formatDecimalAmount(
  val: string | number | null | undefined,
  options?: {
    locale?: 'en-IN' | 'en-US';
    fallback?: string;
    minimumFractionDigits?: number;
    maximumFractionDigits?: number;
  }
): string {
  const fallback = options?.fallback ?? '0.00';
  if (val === undefined || val === null || val === '') return fallback;
  const num = typeof val === 'string' ? parseFloat(val) : val;
  if (!Number.isFinite(num)) return fallback;
  return num.toLocaleString(options?.locale ?? 'en-IN', {
    minimumFractionDigits: options?.minimumFractionDigits ?? 2,
    maximumFractionDigits: options?.maximumFractionDigits ?? 2,
  });
}

export function formatCodeCurrency(
  val: string | number | null | undefined,
  currency = 'INR',
  options?: { withSign?: boolean; locale?: 'en-IN' | 'en-US'; fallback?: string }
): string {
  const fallback = options?.fallback ?? '—';
  if (val === undefined || val === null || val === '') return fallback;
  const num = typeof val === 'string' ? parseFloat(val) : val;
  if (!Number.isFinite(num)) return fallback;
  const abs = Math.abs(num).toLocaleString(options?.locale ?? 'en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const prefix = num < 0 ? '-' : options?.withSign && num > 0 ? '+' : '';
  return `${prefix}${currency} ${abs}`;
}

export function formatIntlCurrency(
  amount: string | number | null | undefined,
  currency = 'INR',
  maximumFractionDigits = 2
): string {
  if (amount === undefined || amount === null || amount === '') return '—';
  const num = typeof amount === 'number' ? amount : Number(amount);
  if (Number.isNaN(num)) return `${currency} ${amount}`;
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency,
      maximumFractionDigits,
    }).format(num);
  } catch {
    return `${currency} ${num.toLocaleString('en-IN', { maximumFractionDigits })}`;
  }
}

export function formatCompactIndianNumber(val: string | number | null | undefined): string {
  if (val === undefined || val === null || val === '') return '—';
  const num = typeof val === 'number' ? val : parseFloat(val);
  if (!Number.isFinite(num)) return '—';
  if (Math.abs(num) >= 10_000_000) return `${(num / 10_000_000).toFixed(2)}Cr`;
  if (Math.abs(num) >= 100_000) return `${(num / 100_000).toFixed(2)}L`;
  if (Math.abs(num) >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
  return num.toLocaleString('en-IN', { maximumFractionDigits: 0 });
}

export function formatShortDate(
  dateStr: string | null | undefined,
  options?: { includeYear?: boolean; fallback?: string }
): string {
  if (!dateStr) return options?.fallback ?? '';
  const parsed = new Date(dateStr);
  if (Number.isNaN(parsed.getTime())) return dateStr;
  return parsed.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    ...(options?.includeYear ? { year: 'numeric' } : {}),
  });
}

export function formatSignedPercent(
  val: string | number | null | undefined,
  fractionDigits = 2
): { text: string; tone: 'pos' | 'neg' | 'neutral' } {
  if (val === undefined || val === null || val === '') {
    return { text: '—', tone: 'neutral' };
  }
  const num = typeof val === 'number' ? val : parseFloat(val);
  if (!Number.isFinite(num)) return { text: '—', tone: 'neutral' };
  const sign = num > 0 ? '+' : '';
  return {
    text: `${sign}${num.toFixed(fractionDigits)}%`,
    tone: num > 0 ? 'pos' : num < 0 ? 'neg' : 'neutral',
  };
}
