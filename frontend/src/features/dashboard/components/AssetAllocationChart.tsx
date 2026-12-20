import React, { useState } from 'react';
import { PieChart, Layers, Briefcase, AlertTriangle } from 'lucide-react';
import { useDashboardAllocation } from '../hooks/useDashboard';
import { formatDecimalAmount } from '@/shared/utils/formatters';
import styles from './DashboardSection.module.css';

interface AssetAllocationChartProps {
  portfolioId?: string;
  currency?: string;
  className?: string;
}

const CATEGORY_COLORS: Record<string, string> = {
  equity: '#6366f1',
  mutual_funds: '#3b82f6',
  fixed_income: '#10b981',
  cash: '#14b8a6',
  gold: '#f59e0b',
  real_estate: '#8b5cf6',
  crypto: '#ec4899',
};

const PORTFOLIO_PALETTE = ['#6366f1', '#10b981', '#f59e0b', '#ec4899', '#3b82f6', '#8b5cf6'];
const DEFAULT_COLOR = '#94a3b8';

export const AssetAllocationChart: React.FC<AssetAllocationChartProps> = ({
  portfolioId,
  currency,
  className = '',
}) => {
  const [viewMode, setViewMode] = useState<'asset_class' | 'portfolio'>('asset_class');
  const { data: allocation, isLoading, isError, refetch } = useDashboardAllocation(portfolioId, currency);

  if (isLoading) {
    return (
      <div className={`${styles.panel} ${styles.stateCompact} animate-pulse ${className}`.trim()}>
        <span className={styles.stateDesc}>Loading asset allocation...</span>
      </div>
    );
  }

  if (isError || !allocation) {
    return (
      <div className={`${styles.panel} ${styles.stateCompact} ${className}`.trim()} role="alert">
        <AlertTriangle className="h-5 w-5 text-[var(--color-warning-text)]" aria-hidden="true" />
        <span className={styles.stateTitle}>Allocation Data Unavailable</span>
        <span className={styles.stateDesc}>
          Verify investment valuations to compute distribution.
        </span>
        <button
          type="button"
          onClick={() => refetch()}
          className="mt-2 px-3 py-1 rounded-lg border border-[var(--color-border-base)] text-xs font-semibold hover:bg-[var(--color-surface-hover)]"
        >
          Retry
        </button>
      </div>
    );
  }

  const items =
    viewMode === 'asset_class'
      ? allocation.asset_class_allocation
      : allocation.portfolio_allocation;

  const denominator = parseFloat(allocation.denominator_value || '0');

  return (
    <section className={`${styles.panel} ${className}`.trim()}>
      <div className={styles.panelHeader}>
        <div className={styles.panelHeadingGroup}>
          <h2 className={styles.panelTitle}>
            <PieChart className={styles.panelTitleIcon} aria-hidden="true" />
            <span>Asset Allocation</span>
          </h2>
        </div>

        <div className={styles.segmentedGroup} role="group" aria-label="Allocation breakdown mode">
          <button
            type="button"
            onClick={() => setViewMode('asset_class')}
            className={`${styles.segmentedBtn} ${
              viewMode === 'asset_class' ? styles.segmentedBtnActive : ''
            }`.trim()}
          >
            <Layers className="h-3 w-3" aria-hidden="true" />
            <span>Asset Class</span>
          </button>
          <button
            type="button"
            onClick={() => setViewMode('portfolio')}
            className={`${styles.segmentedBtn} ${
              viewMode === 'portfolio' ? styles.segmentedBtnActive : ''
            }`.trim()}
          >
            <Briefcase className="h-3 w-3" aria-hidden="true" />
            <span>Portfolio</span>
          </button>
        </div>
      </div>

      {items.length === 0 || denominator <= 0 ? (
        <div className={styles.stateCompact}>
          <PieChart className="h-6 w-6 text-[var(--color-text-muted)] opacity-50" aria-hidden="true" />
          <span className={styles.stateDesc}>No valued holdings to display in this scope.</span>
          {allocation.unvalued_count > 0 && (
            <span className="text-[11px] text-[var(--color-warning-text)]">
              ({allocation.unvalued_count} holdings currently unvalued)
            </span>
          )}
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          {/* Primary Focus: Segmented Visual Distribution Bar */}
          <div className="h-2.5 w-full rounded-full bg-[var(--color-bg-subtle)] overflow-hidden flex">
            {items.map((item, idx) => {
              const pct = parseFloat(item.percentage);
              const itemName = 'display_name' in item ? item.display_name : item.portfolio_name;
              const color =
                viewMode === 'asset_class' && 'category' in item
                  ? CATEGORY_COLORS[item.category] || DEFAULT_COLOR
                  : PORTFOLIO_PALETTE[idx % PORTFOLIO_PALETTE.length];

              if (pct <= 0) return null;

              return (
                <div
                  key={idx}
                  style={{ width: `${pct}%`, backgroundColor: color }}
                  className="h-full transition-opacity duration-200 hover:opacity-90 first:rounded-l-full last:rounded-r-full"
                  title={`${itemName}: ${pct}%`}
                />
              );
            })}
          </div>

          {/* Secondary: Compact Breakdown Rows */}
          <div className={styles.rowScroll}>
            {items.map((item, idx) => {
              const name = 'display_name' in item ? item.display_name : item.portfolio_name;
              const val = formatDecimalAmount(item.total_value, {
                locale: 'en-US',
                fallback: '0.00',
              });
              const pct = item.percentage;
              const color =
                viewMode === 'asset_class' && 'category' in item
                  ? CATEGORY_COLORS[item.category] || DEFAULT_COLOR
                  : PORTFOLIO_PALETTE[idx % PORTFOLIO_PALETTE.length];

              return (
                <div key={idx} className={styles.rowItem}>
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="h-2.5 w-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: color }}
                      aria-hidden="true"
                    />
                    <span className={styles.rowPrimary}>{name}</span>
                    <span className="text-[10px] text-[var(--color-text-muted)] shrink-0">
                      ({item.count} {item.count === 1 ? 'asset' : 'assets'})
                    </span>
                  </div>

                  <div className="flex items-center gap-3 shrink-0 text-xs">
                    <span className="font-medium text-[var(--color-text-secondary)] tabular-nums">
                      {allocation.currency} {val}
                    </span>
                    <span className="font-bold text-[var(--color-brand-primary)] min-w-[44px] text-right tabular-nums">
                      {pct}%
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Tertiary: Total & Completeness Footnote */}
          <div className={styles.footnoteBar}>
            <span className="truncate tabular-nums">
              Total: {allocation.currency}{' '}
              {formatDecimalAmount(denominator, { locale: 'en-US', fallback: '0.00' })}
            </span>
            {allocation.has_unvalued_assets && (
              <span className="text-[var(--color-warning-text)] font-medium">
                * Excludes {allocation.unvalued_count} unvalued{' '}
                {allocation.unvalued_count === 1 ? 'holding' : 'holdings'}
              </span>
            )}
          </div>
        </div>
      )}
    </section>
  );
};
