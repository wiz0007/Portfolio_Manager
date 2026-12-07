export function formatAccountDuration(dateJoined: string | null | undefined, now: Date = new Date()): string {
  if (!dateJoined) return '0 days';
  const joined = new Date(dateJoined);
  if (Number.isNaN(joined.getTime())) return '—';

  const diffMs = Math.max(now.getTime() - joined.getTime(), 0);
  const days = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  if (days === 0) return 'Today';
  if (days === 1) return '1 day';
  if (days < 30) return `${days} days`;

  const months = Math.floor(days / 30);
  if (months < 12) return months === 1 ? '1 month' : `${months} months`;

  const years = Math.floor(months / 12);
  const remMonths = months % 12;
  const yearLabel = years === 1 ? '1 year' : `${years} years`;
  if (remMonths === 0) return yearLabel;
  const monthLabel = remMonths === 1 ? '1 month' : `${remMonths} months`;
  return `${yearLabel}, ${monthLabel}`;
}
