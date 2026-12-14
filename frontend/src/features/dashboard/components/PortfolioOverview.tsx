import React from 'react';
import { AlertCircle, HelpCircle } from 'lucide-react';
import { DashboardOverview } from '../types/dashboard';
import styles from './DashboardSection.module.css';

interface PortfolioOverviewProps {
  overview?: DashboardOverview;
  isLoading?: boolean;
}

export const PortfolioOverview: React.FC<PortfolioOverviewProps> = ({
  overview,
  isLoading = false,
}) => {
  if (isLoading || !overview) {
    return (
      <div className={styles.kpiGrid}>
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className={`${styles.kpiCard} h-24 animate-pulse`} />
        ))}
      </div>
    );
  }

  const summary = overview.summary;
  const currency = summary?.currency || 'INR';

  const formatCurrency = (val?: string | number) => {
    if (val === undefined || val === null) return '0.00';
    const num = typeof val === 'string' ? parseFloat(val) : val;
    return isNaN(num)
      ? '0.00'
      : num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  const totalCurrent = summary?.total_current_value || '0.00';
  const totalInvested = summary?.total_invested_capital || '0.00';
  const absGainLoss = summary?.absolute_gain_loss || '0.00';
  const glPct = summary?.gain_loss_percentage;

  const isPositive = parseFloat(absGainLoss) > 0;
  const isNegative = parseFloat(absGainLoss) < 0;

  const valueColorClass = isPositive
    ? styles.kpiValuePositive
    : isNegative
      ? styles.kpiValueNegative
      : '';

  const trendBadgeClass = isPositive
    ? styles.kpiTrendPositive
    : isNegative
      ? styles.kpiTrendNegative
      : styles.kpiTrendNeutral;

  const hasMultipleCurrencies =
    overview.totals_by_currency && Object.keys(overview.totals_by_currency).length > 1;

  return (
    <div className="space-y-3">
      {hasMultipleCurrencies && (
        <div className={styles.warningAlert}>
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <strong>Multi-Currency Portfolio:</strong> Assets span{' '}
            {Object.keys(overview.totals_by_currency!).join(', ')}. Summary displays{' '}
            {currency}; see currency breakdown below.
          </span>
        </div>
      )}

      {/* 1 Primary KPI (Total Current Value), 2 Secondary KPIs (Invested, Gain/Loss), 1 Tertiary (Data Reliability) */}
      <div className={styles.kpiGrid}>
        <div className={`${styles.kpiCard} ${styles.kpiCardPrimary}`}>
          <div className={styles.kpiLabel}>Total Current Value</div>
          <div className={styles.kpiValueRow}>
            <span className={styles.kpiCurrency}>{currency}</span>
            <span className={styles.kpiValuePrimary}>{formatCurrency(totalCurrent)}</span>
          </div>
          <div className={styles.kpiFooter}>
            <span>{overview.active_investment_count ?? 0} active holdings</span>
          </div>
        </div>

        <div className={styles.kpiCard}>
          <div className={styles.kpiLabel}>Invested Capital</div>
          <div className={styles.kpiValueRow}>
            <span className={styles.kpiCurrency}>{currency}</span>
            <span className={styles.kpiValue}>{formatCurrency(totalInvested)}</span>
          </div>
          <div className={styles.kpiFooter}>
            <span>
              {overview.portfolio_count}{' '}
              {overview.portfolio_count === 1 ? 'portfolio' : 'portfolios'}
            </span>
          </div>
        </div>

        <div className={styles.kpiCard}>
          <div className={styles.kpiLabel}>Unrealized Gain / Loss</div>
          <div className={styles.kpiValueRow}>
            <span className={styles.kpiCurrency}>{currency}</span>
            <span className={`${styles.kpiValue} ${valueColorClass}`.trim()}>
              {isPositive ? `+${formatCurrency(absGainLoss)}` : formatCurrency(absGainLoss)}
            </span>
          </div>
          <div className={styles.kpiFooter}>
            {glPct !== null && glPct !== undefined ? (
              <span className={`${styles.kpiTrendBadge} ${trendBadgeClass}`}>
                {isPositive ? `+${parseFloat(glPct).toFixed(2)}%` : `${parseFloat(glPct).toFixed(2)}%`}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1">
                <HelpCircle className="h-3 w-3" aria-hidden="true" />
                <span>N/A (Zero invested capital)</span>
              </span>
            )}
          </div>
        </div>

        <div className={`${styles.kpiCard} ${styles.kpiCardTertiary}`}>
          <div className={styles.kpiLabel}>Data Reliability</div>
          <div className={styles.kpiValueRow}>
            <span className={styles.kpiValue}>
              {overview.data_completeness?.completeness_percentage !== undefined
                ? `${overview.data_completeness.completeness_percentage}%`
                : '100%'}
            </span>
            <span className={styles.kpiCurrency}>coverage</span>
          </div>
          <div className={styles.kpiFooter}>
            <span>
              {overview.data_completeness?.valued_holdings ?? 0} of{' '}
              {overview.data_completeness?.total_active_holdings ?? 0} valued
            </span>
            {(overview.data_completeness?.unvalued_holdings ?? 0) > 0 && (
              <span className={styles.diagCountWarn}>
                {overview.data_completeness?.unvalued_holdings} unvalued
              </span>
            )}
          </div>
        </div>
      </div>

      {hasMultipleCurrencies && overview.totals_by_currency && (
        <div className="space-y-2 pt-1">
          <div className={styles.kpiLabel}>Currency Breakdown</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
            {Object.entries(overview.totals_by_currency).map(([currKey, currSummary]) => {
              const cGainLoss = currSummary.absolute_gain_loss || '0.00';
              const cIsPos = parseFloat(cGainLoss) > 0;
              const cIsNeg = parseFloat(cGainLoss) < 0;
              const cColor = cIsPos
                ? styles.kpiValuePositive
                : cIsNeg
                  ? styles.kpiValueNegative
                  : '';
              return (
                <div key={currKey} className={`${styles.kpiCard} ${styles.kpiCardTertiary}`}>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-xs text-[var(--color-text-primary)]">
                      {currKey}
                    </span>
                    <span className="text-[11px] text-[var(--color-text-muted)]">
                      {currSummary.total_investment_count}{' '}
                      {currSummary.total_investment_count === 1 ? 'asset' : 'assets'}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between text-xs">
                    <span className="text-[var(--color-text-muted)]">Value</span>
                    <span className="font-semibold text-[var(--color-text-primary)]">
                      {currKey} {formatCurrency(currSummary.total_current_value)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between text-xs">
                    <span className="text-[var(--color-text-muted)]">Invested</span>
                    <span className="text-[var(--color-text-secondary)]">
                      {currKey} {formatCurrency(currSummary.total_invested_capital)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between text-xs pt-1 border-t border-[var(--color-border-subtle)]">
                    <span className="text-[var(--color-text-muted)]">Gain/Loss</span>
                    <span className={`font-semibold ${cColor}`.trim()}>
                      {cIsPos ? `+${formatCurrency(cGainLoss)}` : formatCurrency(cGainLoss)}
                      {currSummary.gain_loss_percentage && (
                        <span className="ml-1 text-[11px]">
                          ({cIsPos ? '+' : ''}
                          {parseFloat(currSummary.gain_loss_percentage).toFixed(2)}%)
                        </span>
                      )}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
