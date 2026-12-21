import React from 'react';
import { PieChart } from 'lucide-react';
import { AllocationItem } from '../types';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from '../pages/AnalyticsPage.module.css';

interface AllocationBreakdownCardProps {
  categories: AllocationItem[];
  currency?: string;
  totalMarketValue: string;
  className?: string;
  asOfDate?: string;
  onAsOfDateChange?: (date: string) => void;
}

const CATEGORY_COLORS = [
  '#10b981',
  '#3b82f6',
  '#f59e0b',
  '#8b5cf6',
  '#ec4899',
  '#14b8a6',
  '#f97316',
];

export const AllocationBreakdownCard: React.FC<AllocationBreakdownCardProps> = ({
  categories,
  currency = 'INR',
  totalMarketValue,
  className = '',
  asOfDate,
  onAsOfDateChange,
}) => {
  const maxMarketDate = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });

  return (
    <section className={`${sectionStyles.panel} ${className}`.trim()}>
      <div className={sectionStyles.panelHeader}>
        <div className={sectionStyles.panelHeadingGroup}>
          <h2 className={sectionStyles.panelTitle}>
            <PieChart className={sectionStyles.panelTitleIcon} aria-hidden="true" />
            <span>Asset Allocation</span>
          </h2>
        </div>

        {onAsOfDateChange && (
          <div className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
            <label htmlFor="alloc-as-of" className="text-[11px]">
              As of
            </label>
            <input
              id="alloc-as-of"
              type="date"
              max={maxMarketDate}
              value={asOfDate || ''}
              onChange={(e) => {
                const nextDate = e.target.value;
                onAsOfDateChange(nextDate && nextDate > maxMarketDate ? maxMarketDate : nextDate);
              }}
              className={styles.dateInput}
            />
          </div>
        )}
      </div>

      <div className="mt-3 mb-3">
        <div className={styles.chartPrimaryVal}>
          {currency} {parseFloat(totalMarketValue).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
        </div>
      </div>

      {categories.length === 0 ? (
        <div className={sectionStyles.stateCompact}>
          <div className={sectionStyles.stateDesc}>No valued holdings for this date.</div>
        </div>
      ) : (
        <>
          {/* Stacked Progress Bar */}
          <div className="h-2.5 w-full rounded-full overflow-hidden flex bg-[var(--color-bg-subtle)] mb-4">
            {categories.map((cat, idx) => (
              <div
                key={cat.key}
                style={{
                  width: `${cat.percentage}%`,
                  backgroundColor: CATEGORY_COLORS[idx % CATEGORY_COLORS.length],
                }}
                className="h-full first:rounded-l-full last:rounded-r-full"
                title={`${cat.name}: ${cat.percentage}%`}
              />
            ))}
          </div>

          {/* Category List */}
          <div className="space-y-2.5">
            {categories.map((cat, idx) => (
              <div key={cat.key} className="flex items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="h-2.5 w-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: CATEGORY_COLORS[idx % CATEGORY_COLORS.length] }}
                    aria-hidden="true"
                  />
                  <span className="font-medium text-[var(--color-text-primary)] truncate">{cat.name}</span>
                  <span className="text-[var(--color-text-muted)] shrink-0">({cat.holding_count})</span>
                </div>
                <div className="flex items-center gap-3 shrink-0 tabular-nums">
                  <span className="text-[var(--color-text-secondary)] font-semibold">
                    {currency} {parseFloat(cat.market_value).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </span>
                  <span className="text-[var(--color-text-muted)] w-11 text-right font-medium">
                    {parseFloat(cat.percentage).toFixed(1)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
};
