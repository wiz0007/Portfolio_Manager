export function formatExactTimestamp(timestamp: string | null | undefined): string {
  if (!timestamp) return 'Never';
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return 'Invalid date';
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatRelativeActivity(
  timestamp: string | null | undefined,
  options: { neverLabel?: string; prefix?: string } = {},
  now: Date = new Date()
): string {
  const { neverLabel = 'Never active', prefix = 'Active ' } = options;
  if (!timestamp) return neverLabel;

  const target = new Date(timestamp);
  if (Number.isNaN(target.getTime())) return neverLabel;

  const diffSeconds = Math.max(Math.floor((now.getTime() - target.getTime()) / 1000), 0);
  if (diffSeconds < 60) return `${prefix}just now`;

  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) {
    return `${prefix}${diffMinutes} ${diffMinutes === 1 ? 'minute' : 'minutes'} ago`;
  }

  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) {
    return `${prefix}${diffHours} ${diffHours === 1 ? 'hour' : 'hours'} ago`;
  }

  const diffDays = Math.floor(diffHours / 24);
  if (diffDays === 1) return `${prefix}yesterday`;
  if (diffDays < 30) return `${prefix}${diffDays} days ago`;

  const diffMonths = Math.floor(diffDays / 30);
  return `${prefix}${diffMonths} ${diffMonths === 1 ? 'month' : 'months'} ago`;
}

export function formatCurrencyAmount(amount: string | number | null | undefined, currency = 'INR'): string {
  if (amount === null || amount === undefined || amount === '') return '—';
  const num = Number(amount);
  if (Number.isNaN(num)) return String(amount);
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: currency || 'INR',
      maximumFractionDigits: 2,
    }).format(num);
  } catch {
    return `${currency} ${num.toFixed(2)}`;
  }
}
