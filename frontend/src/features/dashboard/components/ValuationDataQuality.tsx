import React from 'react';
import { ShieldCheck, AlertTriangle, AlertCircle, Clock, CheckCircle2, HelpCircle } from 'lucide-react';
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
        <span className={styles.stateDesc}>Analyzing data reliability...</span>
      </div>
    );
  }

  if (isError || !qualityData) {
    return null;
  }

  const { overall_status, total_active_holdings, categories } = qualityData;

  const getStatusBadge = () => {
    switch (overall_status) {
      case 'HEALTHY':
        return (
          <span className={`${styles.statusPill} ${styles.statusHealthy}`}>
            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
            <span>Reliable Valuations</span>
          </span>
        );
      case 'WARNING':
        return (
          <span className={`${styles.statusPill} ${styles.statusWarn}`}>
            <Clock className="h-3 w-3" aria-hidden="true" />
            <span>Stale Valuations Detected</span>
          </span>
        );
      case 'INCOMPLETE':
        return (
          <span className={`${styles.statusPill} ${styles.statusError}`}>
            <AlertTriangle className="h-3 w-3" aria-hidden="true" />
            <span>Incomplete Pricing Data</span>
          </span>
        );
    }
  };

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
          <p className={styles.panelMeta}>
            Transparency status on {total_active_holdings} active{' '}
            {total_active_holdings === 1 ? 'holding' : 'holdings'}
          </p>
        </div>

        <div>{getStatusBadge()}</div>
      </div>

      {/* Compact 5-cell breakdown; only non-zero issue categories receive alert accent */}
      <div className={styles.diagGrid}>
        <div className={styles.diagTile}>
          <div className={styles.diagLabel}>
            <span>Up-to-Date</span>
            <CheckCircle2 className="h-3 w-3 text-[var(--color-positive-text)]" aria-hidden="true" />
          </div>
          <div className={`${styles.diagCount} ${styles.diagCountPositive}`}>{valuedCount}</div>
        </div>

        <div className={`${styles.diagTile} ${staleCount > 0 ? styles.diagTileWarn : ''}`.trim()}>
          <div className={styles.diagLabel}>
            <span>Stale</span>
            <Clock
              className={`h-3 w-3 ${staleCount > 0 ? 'text-[var(--color-warning-text)]' : ''}`.trim()}
              aria-hidden="true"
            />
          </div>
          <div className={`${styles.diagCount} ${staleCount > 0 ? styles.diagCountWarn : ''}`.trim()}>
            {staleCount}
          </div>
        </div>

        <div className={`${styles.diagTile} ${missingCount > 0 ? styles.diagTileError : ''}`.trim()}>
          <div className={styles.diagLabel}>
            <span>Missing</span>
            <AlertCircle
              className={`h-3 w-3 ${missingCount > 0 ? 'text-[var(--color-negative-text)]' : ''}`.trim()}
              aria-hidden="true"
            />
          </div>
          <div className={`${styles.diagCount} ${missingCount > 0 ? styles.diagCountError : ''}`.trim()}>
            {missingCount}
          </div>
        </div>

        <div className={`${styles.diagTile} ${awaitingCount > 0 ? styles.diagTileInfo : ''}`.trim()}>
          <div className={styles.diagLabel}>
            <span>Awaiting</span>
            <HelpCircle
              className={`h-3 w-3 ${awaitingCount > 0 ? 'text-[var(--color-info-text)]' : ''}`.trim()}
              aria-hidden="true"
            />
          </div>
          <div className={`${styles.diagCount} ${awaitingCount > 0 ? styles.diagCountInfo : ''}`.trim()}>
            {awaitingCount}
          </div>
        </div>

        <div className={styles.diagTile}>
          <div className={styles.diagLabel}>
            <span>Manual</span>
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
          </div>
          <div className={styles.diagCount}>{unsupportedCount}</div>
        </div>
      </div>
    </section>
  );
};
