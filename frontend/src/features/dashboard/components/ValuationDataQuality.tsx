import React from 'react';
import { ShieldCheck, AlertCircle, Clock, CheckCircle2, HelpCircle } from 'lucide-react';
import { useDashboardDataQuality } from '../hooks/useDashboard';
import styles from './DashboardSection.module.css';

interface ValuationDataQualityProps {
  portfolioId?: string;
  className?: string;
}

export const ValuationDataQuality: React.FC<ValuationDataQualityProps> = ({
  portfolioId,
  className = '',
}) => {
  const { data: qualityData, isLoading, isError } = useDashboardDataQuality(portfolioId);

  if (isLoading) {
    return (
      <div className={`${styles.panel} ${styles.stateCompact} animate-pulse ${className}`.trim()}>
        <span className={styles.stateDesc}>Loading freshness...</span>
      </div>
    );
  }

  if (isError || !qualityData) {
    return null;
  }

  const { total_active_holdings, categories } = qualityData;

  const valuedCount = categories.valued?.count ?? 0;
  const staleCount = categories.stale?.count ?? 0;
  const missingCount = categories.missing_price?.count ?? 0;
  const awaitingCount = categories.awaiting_verification?.count ?? 0;
  const unsupportedCount = categories.unsupported?.count ?? 0;

  return (
    <section className={`${styles.panel} ${className}`.trim()}>
      <div className={styles.panelHeader}>
        <div className={styles.panelHeadingGroup}>
          <h2 className={styles.panelTitle}>
            <ShieldCheck className={styles.panelTitleIcon} aria-hidden="true" />
            <span>Data Reliability & Freshness</span>
          </h2>
        </div>

        <span className={styles.headerCountMeta}>
          {total_active_holdings} {total_active_holdings === 1 ? 'holding' : 'holdings'}
        </span>
      </div>

      {/* Compact inline freshness pills sized to content (no stretched empty boxes) */}
      <div className={styles.diagChipList}>
        <div className={styles.diagChip}>
          <CheckCircle2 className="h-3.5 w-3.5 text-[var(--color-positive-text)] shrink-0" aria-hidden="true" />
          <span className={styles.diagChipLabel}>Up-to-Date</span>
          <span className={`${styles.diagChipCount} ${styles.diagCountPositive}`}>{valuedCount}</span>
        </div>

        <div className={`${styles.diagChip} ${staleCount > 0 ? styles.diagTileWarn : ''}`.trim()}>
          <Clock
            className={`h-3.5 w-3.5 shrink-0 ${staleCount > 0 ? 'text-[var(--color-warning-text)]' : ''}`.trim()}
            aria-hidden="true"
          />
          <span className={styles.diagChipLabel}>Stale</span>
          <span className={`${styles.diagChipCount} ${staleCount > 0 ? styles.diagCountWarn : ''}`.trim()}>
            {staleCount}
          </span>
        </div>

        <div className={`${styles.diagChip} ${missingCount > 0 ? styles.diagTileError : ''}`.trim()}>
          <AlertCircle
            className={`h-3.5 w-3.5 shrink-0 ${missingCount > 0 ? 'text-[var(--color-negative-text)]' : ''}`.trim()}
            aria-hidden="true"
          />
          <span className={styles.diagChipLabel}>Missing</span>
          <span className={`${styles.diagChipCount} ${missingCount > 0 ? styles.diagCountError : ''}`.trim()}>
            {missingCount}
          </span>
        </div>

        <div className={`${styles.diagChip} ${awaitingCount > 0 ? styles.diagTileInfo : ''}`.trim()}>
          <HelpCircle
            className={`h-3.5 w-3.5 shrink-0 ${awaitingCount > 0 ? 'text-[var(--color-info-text)]' : ''}`.trim()}
            aria-hidden="true"
          />
          <span className={styles.diagChipLabel}>Awaiting</span>
          <span className={`${styles.diagChipCount} ${awaitingCount > 0 ? styles.diagCountInfo : ''}`.trim()}>
            {awaitingCount}
          </span>
        </div>

        <div className={styles.diagChip}>
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className={styles.diagChipLabel}>Manual</span>
          <span className={styles.diagChipCount}>{unsupportedCount}</span>
        </div>
      </div>
    </section>
  );
};
