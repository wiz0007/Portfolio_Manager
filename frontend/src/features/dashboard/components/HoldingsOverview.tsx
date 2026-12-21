import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpDown,
  Briefcase,
  ExternalLink,
  Layers,
  ChevronLeft,
  ChevronRight,
  TrendingUp,
} from 'lucide-react';
import { useDashboardHoldings } from '../hooks/useDashboard';
import { PriceFreshnessBadge } from '@/features/watchlists/components/PriceFreshnessBadge';
import { formatDecimalAmount } from '@/shared/utils/formatters';
import styles from './DashboardSection.module.css';

interface HoldingsOverviewProps {
  portfolioId?: string;
  className?: string;
}

const CATEGORIES = [
  { id: '', label: 'All Assets' },
  { id: 'equity', label: 'Equities' },
  { id: 'mutual_funds', label: 'Mutual Funds' },
  { id: 'fixed_income', label: 'Fixed Income' },
  { id: 'cash', label: 'Cash & Deposits' },
  { id: 'gold', label: 'Gold & Metals' },
  { id: 'crypto', label: 'Crypto' },
  { id: 'real_estate', label: 'Real Estate' },
];

export const HoldingsOverview: React.FC<HoldingsOverviewProps> = ({
  portfolioId,
  className = '',
}) => {
  const [category, setCategory] = useState<string>('');
  const [sortBy, setSortBy] = useState<string>('current_value');
  const [order, setOrder] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState<number>(0);
  const limit = 10;

  const { data: holdingsData, isLoading, isError, refetch } = useDashboardHoldings({
    portfolioId,
    category: category || undefined,
    sortBy,
    order,
    limit,
    offset: page * limit,
  });

  const toggleSort = (newSort: string) => {
    if (sortBy === newSort) {
      setOrder(order === 'desc' ? 'asc' : 'desc');
    } else {
      setSortBy(newSort);
      setOrder('desc');
    }
    setPage(0);
  };

  const formatAmount = (val?: string | number) =>
    formatDecimalAmount(val, { locale: 'en-US', fallback: '0.00' });

  const totalPages = holdingsData ? Math.ceil(holdingsData.count / limit) : 1;

  return (
    <section className={`${styles.panel} ${className}`.trim()}>
      <div className={styles.panelHeader}>
        <div className={styles.panelHeadingGroup}>
          <h2 className={styles.panelTitle}>
            <Layers className={styles.panelTitleIcon} aria-hidden="true" />
            <span>Investment Holdings</span>
          </h2>
        </div>

        {/* Scrollable Category Pills */}
        <div className={styles.filterRail} role="group" aria-label="Filter holdings by category">
          {CATEGORIES.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => {
                setCategory(cat.id);
                setPage(0);
              }}
              className={`${styles.filterChip} ${
                category === cat.id ? styles.filterChipActive : ''
              }`.trim()}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className={`${styles.stateCompact} animate-pulse`}>
          <span className={styles.stateDesc}>Loading investment holdings...</span>
        </div>
      ) : isError ? (
        <div className={styles.stateCompact} role="alert">
          <Briefcase className="h-6 w-6 text-[var(--color-negative-text)] opacity-80" aria-hidden="true" />
          <span className={styles.stateTitle}>Unable to load holdings</span>
          <span className={styles.stateDesc}>Check your connection and retry.</span>
          <button
            type="button"
            onClick={() => refetch()}
            className="mt-2 px-3 py-1 rounded-lg border border-[var(--color-border-base)] text-xs font-semibold hover:bg-[var(--color-surface-hover)]"
          >
            Retry
          </button>
        </div>
      ) : !holdingsData || holdingsData.results.length === 0 ? (
        <div className={styles.stateCompact}>
          <Briefcase className="h-6 w-6 text-[var(--color-text-muted)] opacity-50" aria-hidden="true" />
          <span className={styles.stateTitle}>No Holdings Found</span>
          <span className={styles.stateDesc}>
            {category
              ? 'No investments in this category. Try selecting All Assets.'
              : 'You have not added any investments to this portfolio yet.'}
          </span>
        </div>
      ) : (
        <div className="mt-2.5">
          {/* Desktop Table View */}
          <div className="hidden lg:block overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--color-border-subtle)] text-[11px] text-[var(--color-text-muted)] uppercase font-semibold">
                  <th
                    className="pb-2.5"
                    aria-sort={sortBy === 'display_name' ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort('display_name')}
                      className="inline-flex items-center gap-1 hover:text-[var(--color-text-primary)] uppercase font-semibold"
                    >
                      <span>Investment</span>
                      <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th className="pb-2.5">Portfolio</th>
                  <th
                    className="pb-2.5 text-right"
                    aria-sort={sortBy === 'invested_capital' ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort('invested_capital')}
                      className="inline-flex items-center justify-end gap-1 ml-auto hover:text-[var(--color-text-primary)] uppercase font-semibold"
                    >
                      <span>Invested</span>
                      <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th
                    className="pb-2.5 text-right"
                    aria-sort={sortBy === 'current_value' ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort('current_value')}
                      className="inline-flex items-center justify-end gap-1 ml-auto hover:text-[var(--color-text-primary)] uppercase font-semibold"
                    >
                      <span>Current Value</span>
                      <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th
                    className="pb-2.5 text-right"
                    aria-sort={sortBy === 'gain_loss' ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort('gain_loss')}
                      className="inline-flex items-center justify-end gap-1 ml-auto hover:text-[var(--color-text-primary)] uppercase font-semibold"
                    >
                      <span>Return</span>
                      <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th className="pb-2.5 text-center">Freshness</th>
                  <th className="pb-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border-subtle)]">
                {holdingsData.results.map((holding) => {
                  const absGain = parseFloat(holding.absolute_gain_loss);
                  const isPos = absGain > 0;
                  const isNeg = absGain < 0;
                  const returnColor = isPos
                    ? 'text-[var(--color-positive-text)]'
                    : isNeg
                      ? 'text-[var(--color-negative-text)]'
                      : 'text-[var(--color-text-muted)]';

                  return (
                    <tr
                      key={holding.id}
                      className="hover:bg-[var(--color-surface-hover)] transition-colors"
                    >
                      <td className="py-2.5 pr-3">
                        {holding.instrument_id ? (
                          <Link
                            to={`/markets?instrument=${holding.instrument_id}`}
                            title="Open chart in Markets"
                            className="inline-flex items-center gap-1.5 font-semibold text-[var(--color-text-primary)] hover:text-[var(--color-brand-primary)] transition-colors max-w-xs"
                          >
                            <span className="truncate">{holding.display_name}</span>
                            <TrendingUp className="h-3 w-3 shrink-0 opacity-70" aria-hidden="true" />
                          </Link>
                        ) : (
                          <div className="font-semibold text-[var(--color-text-primary)] truncate max-w-xs">
                            {holding.display_name}
                          </div>
                        )}
                        <div className="text-[10px] text-[var(--color-text-muted)] flex items-center gap-1.5 mt-0.5">
                          <span className="capitalize">{holding.category.replace('_', ' ')}</span>
                          {holding.quantity && <span>• {holding.quantity} units</span>}
                        </div>
                      </td>

                      <td className="py-2.5 px-2 text-[var(--color-text-secondary)]">
                        <span className="inline-block px-2 py-0.5 rounded bg-[var(--color-bg-subtle)] text-[11px] font-medium text-[var(--color-text-primary)]">
                          {holding.portfolio_name}
                        </span>
                      </td>

                      <td className="py-2.5 px-2 text-right font-medium text-[var(--color-text-muted)] tabular-nums">
                        {holding.currency} {formatAmount(holding.invested_capital)}
                      </td>

                      <td className="py-2.5 px-2 text-right font-bold text-[var(--color-text-primary)] tabular-nums">
                        {holding.currency} {formatAmount(holding.current_value)}
                      </td>

                      <td className="py-2.5 px-2 text-right tabular-nums">
                        <div className={`font-semibold ${returnColor}`}>
                          {isPos
                            ? `+${formatAmount(holding.absolute_gain_loss)}`
                            : formatAmount(holding.absolute_gain_loss)}
                        </div>
                        <div className={`text-[10px] font-medium ${returnColor}`}>
                          {holding.gain_loss_percentage !== null
                            ? `${isPos ? '+' : ''}${parseFloat(holding.gain_loss_percentage).toFixed(2)}%`
                            : 'N/A'}
                        </div>
                      </td>

                      <td className="py-2.5 px-2 text-center">
                        <PriceFreshnessBadge
                          status={holding.price_freshness}
                          effectiveAt={holding.price_effective_at}
                          publishedAt={holding.price_published_at}
                          ageSeconds={holding.price_age_seconds}
                        />
                      </td>

                      <td className="py-2.5 pl-2 text-right">
                        <Link
                          to={`/portfolios/${holding.portfolio_id}?holding=${holding.id}`}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--color-brand-primary)] hover:underline"
                        >
                          <span>Details</span>
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile Card View */}
          <div className="lg:hidden space-y-2.5">
            {holdingsData.results.map((holding) => {
              const absGain = parseFloat(holding.absolute_gain_loss);
              const isPos = absGain > 0;
              const isNeg = absGain < 0;
              const returnColor = isPos
                ? 'text-[var(--color-positive-text)]'
                : isNeg
                  ? 'text-[var(--color-negative-text)]'
                  : 'text-[var(--color-text-muted)]';

              return (
                <div
                  key={holding.id}
                  className="rounded-xl border border-[var(--color-border-subtle)] bg-[var(--color-bg-subtle)] p-3.5 space-y-2 min-w-0"
                >
                  <div className="flex items-start justify-between gap-2 min-w-0">
                    <div className="min-w-0">
                      {holding.instrument_id ? (
                        <Link
                          to={`/markets?instrument=${holding.instrument_id}`}
                          className="font-semibold text-[var(--color-text-primary)] hover:text-[var(--color-brand-primary)] text-sm truncate block"
                        >
                          {holding.display_name}
                        </Link>
                      ) : (
                        <div className="font-semibold text-[var(--color-text-primary)] text-sm truncate">
                          {holding.display_name}
                        </div>
                      )}
                      <div className="text-[10px] text-[var(--color-text-muted)] mt-0.5 truncate">
                        {holding.portfolio_name} • {holding.category.replace('_', ' ')}
                      </div>
                    </div>
                    <PriceFreshnessBadge
                      status={holding.price_freshness}
                      effectiveAt={holding.price_effective_at}
                      publishedAt={holding.price_published_at}
                      ageSeconds={holding.price_age_seconds}
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs pt-2 border-t border-[var(--color-border-subtle)]">
                    <div className="min-w-0">
                      <span className="text-[10px] text-[var(--color-text-muted)] block uppercase">
                        Invested
                      </span>
                      <span className="font-medium text-[var(--color-text-secondary)] tabular-nums">
                        {holding.currency} {formatAmount(holding.invested_capital)}
                      </span>
                    </div>
                    <div className="text-right min-w-0">
                      <span className="text-[10px] text-[var(--color-text-muted)] block uppercase">
                        Current Value
                      </span>
                      <span className="font-bold text-[var(--color-text-primary)] tabular-nums">
                        {holding.currency} {formatAmount(holding.current_value)}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-[var(--color-border-subtle)] text-xs gap-2">
                    <span className={`font-semibold tabular-nums ${returnColor}`}>
                      {isPos
                        ? `+${formatAmount(holding.absolute_gain_loss)}`
                        : formatAmount(holding.absolute_gain_loss)}
                      {holding.gain_loss_percentage &&
                        ` (${isPos ? '+' : ''}${parseFloat(holding.gain_loss_percentage).toFixed(2)}%)`}
                    </span>
                    <Link
                      to={`/portfolios/${holding.portfolio_id}?holding=${holding.id}`}
                      className="text-xs font-semibold text-[var(--color-brand-primary)] inline-flex items-center gap-1 hover:underline shrink-0"
                    >
                      <span>View</span>
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>

          {totalPages > 1 && (
            <div className={styles.footnoteBar}>
              <span>
                Showing {page * limit + 1}–{Math.min((page + 1) * limit, holdingsData.count)} of{' '}
                {holdingsData.count} holdings
              </span>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  aria-label="Previous holdings page"
                  className="p-1.5 rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-base)] text-[var(--color-text-primary)] disabled:opacity-40 disabled:cursor-not-allowed hover:bg-[var(--color-surface-hover)]"
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <span className="font-semibold px-1.5">
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page >= totalPages - 1}
                  onClick={() => setPage((p) => p + 1)}
                  aria-label="Next holdings page"
                  className="p-1.5 rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-base)] text-[var(--color-text-primary)] disabled:opacity-40 disabled:cursor-not-allowed hover:bg-[var(--color-surface-hover)]"
                >
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
};
