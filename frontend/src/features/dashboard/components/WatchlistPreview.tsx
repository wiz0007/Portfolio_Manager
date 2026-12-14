import React from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, ArrowRight } from 'lucide-react';
import { useDashboardWatchlistPreview } from '../hooks/useDashboard';
import { PriceFreshnessBadge } from '@/features/watchlists/components/PriceFreshnessBadge';
import { PriceMovement } from '@/features/watchlists/components/PriceMovement';
import styles from './DashboardSection.module.css';

interface WatchlistPreviewProps {
  className?: string;
}

export const WatchlistPreview: React.FC<WatchlistPreviewProps> = ({
  className = '',
}) => {
  const { data: items, isLoading, isError } = useDashboardWatchlistPreview(5);

  if (isLoading) {
    return (
      <div className={`${styles.panel} ${styles.stateCompact} animate-pulse ${className}`.trim()}>
        <span className={styles.stateDesc}>Loading watchlist preview...</span>
      </div>
    );
  }

  if (isError || !items) {
    return null;
  }

  const formatPrice = (val?: string | number | null) => {
    if (val === undefined || val === null) return '—';
    const num = typeof val === 'string' ? parseFloat(val) : val;
    return isNaN(num)
      ? '—'
      : num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  return (
    <section className={`${styles.panel} ${className}`.trim()}>
      <div className={styles.panelHeader}>
        <div className={styles.panelHeadingGroup}>
          <h2 className={styles.panelTitle}>
            <Bookmark className={styles.panelTitleIcon} aria-hidden="true" />
            <span>Watchlist Preview</span>
          </h2>
        </div>

        <Link to="/watchlist" className={styles.headerLink}>
          <span>View All</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      {items.length === 0 ? (
        <div className={styles.stateCompact}>
          <span className={styles.stateTitle}>Watchlist is Empty</span>
          <span className={styles.stateDesc}>
            Track symbols independently of your owned holdings.
          </span>
          <Link to="/watchlist" className={styles.primaryActionLink}>
            Explore Catalogue
          </Link>
        </div>
      ) : (
        <div className={styles.rowScroll}>
          {items.map((item) => {
            const inst = item.instrument;
            const md = item.market_data;

            return (
              <div key={item.id} className={styles.rowItem}>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <span className={styles.rowPrimary}>{inst.symbol}</span>
                    <span className="text-[10px] text-[var(--color-text-muted)] shrink-0">
                      ({inst.exchange || inst.asset_class})
                    </span>
                  </div>
                  <div className="text-[11px] text-[var(--color-text-muted)] truncate max-w-xs mt-0.5">
                    {inst.name}
                  </div>
                </div>

                <div className={styles.rowValueCol}>
                  <div className="font-bold text-xs text-[var(--color-text-primary)] flex items-center justify-end gap-1.5 tabular-nums">
                    <span>
                      {inst.currency} {formatPrice(md?.price)}
                    </span>
                    <PriceFreshnessBadge
                      status={md?.status ?? 'MISSING'}
                      isSynthetic={md?.is_synthetic}
                      effectiveAt={md?.effective_at}
                      publishedAt={md?.published_at}
                      ageSeconds={md?.age_seconds}
                    />
                  </div>

                  {md?.movement && (
                    <div className="mt-0.5 flex justify-end">
                      <PriceMovement movement={md.movement} currency={inst.currency} />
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
