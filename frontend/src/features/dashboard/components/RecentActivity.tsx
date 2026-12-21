import React from 'react';
import { History, ArrowDownLeft, ArrowUpRight, DollarSign, Clock, AlertCircle } from 'lucide-react';
import { useDashboardRecentActivity } from '../hooks/useDashboard';
import { formatDecimalAmount, formatShortDate } from '@/shared/utils/formatters';
import styles from './DashboardSection.module.css';

interface RecentActivityProps {
  portfolioId?: string;
  className?: string;
}

export const RecentActivity: React.FC<RecentActivityProps> = ({
  portfolioId,
  className = '',
}) => {
  const { data: transactions, isLoading, isError, refetch } = useDashboardRecentActivity(portfolioId, 10);

  if (isLoading) {
    return (
      <div className={`${styles.panel} ${styles.stateCompact} animate-pulse ${className}`.trim()}>
        <span className={styles.stateDesc}>Loading recent activity...</span>
      </div>
    );
  }

  if (isError || !transactions) {
    return (
      <div className={`${styles.panel} ${styles.stateCompact} ${className}`.trim()} role="alert">
        <AlertCircle className="h-5 w-5 text-[var(--color-warning-text)]" aria-hidden="true" />
        <span className={styles.stateTitle}>Recent Activity Unavailable</span>
        <span className={styles.stateDesc}>Unable to load transactions.</span>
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

  const formatAmount = (val?: string | number) =>
    formatDecimalAmount(val, { locale: 'en-US', fallback: '0.00' });

  const getTxTypeBadge = (type: string) => {
    const upper = type.toUpperCase();
    const isBuy = upper.includes('BUY') || upper.includes('PURCHASE');
    const isSell = upper.includes('SELL');
    const isIncome = upper.includes('DIVIDEND') || upper.includes('INTEREST');

    if (isBuy) {
      return (
        <span className={`${styles.statusPill} ${styles.statusHealthy}`}>
          <ArrowDownLeft className="h-3 w-3" aria-hidden="true" />
          <span>{type.replace('_', ' ')}</span>
        </span>
      );
    }
    if (isSell) {
      return (
        <span className={`${styles.statusPill} ${styles.statusError}`}>
          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
          <span>{type.replace('_', ' ')}</span>
        </span>
      );
    }
    if (isIncome) {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[var(--color-info-subtle)] text-[var(--color-info-text)]">
          <DollarSign className="h-3 w-3" aria-hidden="true" />
          <span>{type.replace('_', ' ')}</span>
        </span>
      );
    }
    return (
      <span className={`${styles.statusPill} ${styles.statusNeutral}`}>
        <span>{type.replace('_', ' ')}</span>
      </span>
    );
  };

  return (
    <section className={`${styles.panel} ${className}`.trim()}>
      <div className={styles.panelHeader}>
        <div className={styles.panelHeadingGroup}>
          <h2 className={styles.panelTitle}>
            <History className={styles.panelTitleIcon} aria-hidden="true" />
            <span>Recent Activity</span>
          </h2>
        </div>
      </div>

      {transactions.length === 0 ? (
        <div className={styles.stateCompact}>
          <History className="h-6 w-6 text-[var(--color-text-muted)] opacity-50" aria-hidden="true" />
          <span className={styles.stateTitle}>No Transactions Recorded</span>
          <span className={styles.stateDesc}>
            Buys, sales, and payouts appear here automatically.
          </span>
        </div>
      ) : (
        <div className={styles.rowScroll}>
          {transactions.map((tx) => {
            const dateStr = formatShortDate(tx.transaction_date, { includeYear: true });

            const feesNum = parseFloat(tx.fees || '0') + parseFloat(tx.taxes || '0');

            return (
              <div key={tx.id} className={styles.rowItem}>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className={styles.rowPrimary}>{tx.investment_name}</span>
                    {getTxTypeBadge(tx.transaction_type)}
                  </div>
                  <div className={styles.rowSecondary}>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" aria-hidden="true" /> {dateStr}
                    </span>
                    <span>• {tx.portfolio_name}</span>
                    {parseFloat(tx.units) > 0 && (
                      <span>
                        • {tx.units} units @ {tx.currency} {formatAmount(tx.price_per_unit)}
                      </span>
                    )}
                  </div>
                </div>

                <div className={styles.rowValueCol}>
                  <div className="font-bold text-xs text-[var(--color-text-primary)] tabular-nums">
                    {tx.currency} {formatAmount(tx.net_cash_flow || tx.amount)}
                  </div>
                  {feesNum > 0 && (
                    <div className="text-[10px] text-[var(--color-text-muted)]">
                      incl. {tx.currency} {formatAmount(feesNum)} fees/tax
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};
