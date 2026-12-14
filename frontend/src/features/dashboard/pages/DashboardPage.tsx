import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Briefcase,
  ArrowRight,
  Plus,
  Calendar,
  AlertTriangle,
  RotateCw,
  PlusCircle,
} from 'lucide-react';
import { useCurrentUser } from '@/features/authentication/hooks/useAuth';
import { useDashboardOverview } from '@/features/dashboard/hooks/useDashboard';
import { useHealthCheck } from '@/shared/hooks/useHealth';
import { Button } from '@/shared/ui/Button';

import { PortfolioSelector } from '../components/PortfolioSelector';
import { PortfolioOverview } from '../components/PortfolioOverview';
import { AssetAllocationChart } from '../components/AssetAllocationChart';
import { HoldingsOverview } from '../components/HoldingsOverview';
import { RecentActivity } from '../components/RecentActivity';
import { ValuationDataQuality } from '../components/ValuationDataQuality';
import { WatchlistPreview } from '../components/WatchlistPreview';
import sectionStyles from '../components/DashboardSection.module.css';
import styles from './DashboardPage.module.css';

export const DashboardPage: React.FC = () => {
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string | undefined>(undefined);

  const { data: currentUser } = useCurrentUser();
  const {
    data: overview,
    isLoading,
    isError,
    refetch,
  } = useDashboardOverview(selectedPortfolioId);
  const { data: healthData, isLoading: isHealthLoading, isError: isHealthError } = useHealthCheck();

  const user = overview?.user || currentUser;

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
      });
    } catch {
      return dateStr;
    }
  };

  const getDbHealthStatus = () => {
    if (isHealthLoading) {
      return {
        label: 'Checking connection...',
        dotClass: styles.statusDotWarn,
        textClass: styles.statusTextWarn,
      };
    }
    if (isHealthError || healthData?.database !== 'connected') {
      return {
        label: 'Connection unavailable',
        dotClass: styles.statusDotErr,
        textClass: styles.statusTextErr,
      };
    }
    return {
      label: 'Service connected',
      dotClass: styles.statusDotOk,
      textClass: styles.statusTextOk,
    };
  };

  const dbHealth = getDbHealthStatus();

  const getPortfolioCountLabel = () => {
    if (isLoading && !overview) return 'Loading active portfolios...';
    if (isError && !overview) return 'Unable to load count';
    if (overview?.portfolio_count === 0) return 'No active portfolios yet';
    return `${overview?.portfolio_count} active portfolio${(overview?.portfolio_count ?? 0) > 1 ? 's' : ''}`;
  };

  return (
    <div className={styles.page}>
      {/* Compact Command Strip (no bloated hero or redundant system card row) */}
      <div className={styles.commandBar}>
        <div className={styles.commandLeft}>
          <div className={styles.greetingRow}>
            <h2 className={styles.greetingTitle}>
              Welcome back, {user?.full_name || 'Investor'}!
            </h2>
            <PortfolioSelector
              selectedPortfolioId={selectedPortfolioId}
              onSelectPortfolio={setSelectedPortfolioId}
            />
          </div>
          <div className={styles.inlineStatusMeta}>
            <span className={styles.statusDotWrap}>
              <span className={`${styles.statusDot} ${dbHealth.dotClass}`} aria-hidden="true" />
              <span className={dbHealth.textClass}>{dbHealth.label}</span>
            </span>
            {overview?.calculated_at && (
              <span>
                • Updated{' '}
                {new Date(overview.calculated_at).toLocaleTimeString([], {
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </span>
            )}
          </div>
        </div>

        {/* 1 Primary CTA (+ Add Investment) + 1 Secondary CTA (+ New Portfolio) */}
        <div className={styles.commandActions}>
          <Link to="/portfolios/new">
            <Button
              variant="outline"
              size="sm"
              className="text-[var(--color-text-primary)] border-[var(--color-border-base)] hover:bg-[var(--color-surface-hover)]"
            >
              <Plus className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" /> New Portfolio
            </Button>
          </Link>
          <Link to="/investments/new">
            <Button
              size="sm"
              className="bg-[var(--color-brand-primary)] text-[var(--color-text-inverse)] hover:bg-[var(--color-brand-primary-hover)]"
            >
              <PlusCircle className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" /> Add Investment
            </Button>
          </Link>
        </div>
      </div>

      {/* API Error State Banner */}
      {isError && (
        <div className={styles.errorBanner} role="alert">
          <div className={styles.errorBannerBody}>
            <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
            <div>
              <div className={styles.errorBannerTitle}>Unable to load dashboard</div>
              <div className={styles.errorBannerSub}>
                Could not retrieve portfolio records. Check connection and retry.
              </div>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={() => refetch()}
            className="border-current text-current hover:opacity-80 shrink-0"
          >
            <RotateCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" /> Retry
          </Button>
        </div>
      )}

      {/* Primary Focus: Key Portfolio Summary Metrics */}
      <PortfolioOverview overview={overview} isLoading={isLoading && !overview} />

      {/* Secondary Band 1: Asset Allocation & Freshness Diagnostics */}
      <div className={styles.twoColGrid}>
        <AssetAllocationChart portfolioId={selectedPortfolioId} />
        <ValuationDataQuality portfolioId={selectedPortfolioId} />
      </div>

      {/* Primary Data Table: Holdings */}
      <HoldingsOverview portfolioId={selectedPortfolioId} />

      {/* Tertiary Lower Band: Recent Activity & Watchlist */}
      <div className={styles.twoColGrid}>
        <RecentActivity portfolioId={selectedPortfolioId} />
        <WatchlistPreview />
      </div>

      {/* Compact Portfolios Section */}
      <section className={sectionStyles.panel}>
        <div className={sectionStyles.panelHeader}>
          <div className={styles.portfolioHeaderLeft}>
            <h2 className={sectionStyles.panelTitle}>
              <Briefcase className={sectionStyles.panelTitleIcon} aria-hidden="true" />
              <span>Your Portfolios</span>
            </h2>
            <span className={styles.portfolioCountBadge}>
              {isLoading && !overview ? '…' : isError && !overview ? '—' : (overview?.portfolio_count ?? 0)}
            </span>
            <span className={styles.portfolioStatusNote}>{getPortfolioCountLabel()}</span>
          </div>

          <div className={styles.portfolioHeaderRight}>
            <Link to="/portfolios/new" className={sectionStyles.headerLink}>
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>New</span>
            </Link>
            <Link to="/portfolios" className={sectionStyles.headerLink}>
              <span>View All</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>

        {/* Loading State Skeleton */}
        {isLoading && !overview && (
          <div className="space-y-2 mt-3">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="rounded-lg bg-[var(--color-bg-subtle)] border border-[var(--color-border-subtle)] animate-pulse h-12"
              />
            ))}
          </div>
        )}

        {/* Error State when no cached overview exists */}
        {isError && !overview && (
          <div className={sectionStyles.stateCompact}>
            <AlertTriangle className="h-5 w-5 text-[var(--color-negative-text)]" aria-hidden="true" />
            <div className={sectionStyles.stateTitle}>Failed to load portfolios</div>
            <p className={sectionStyles.stateDesc}>
              Could not retrieve your portfolio data. Please check your connection and try again.
            </p>
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              <RotateCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" /> Retry
            </Button>
          </div>
        )}

        {/* Empty State */}
        {overview && overview.portfolio_count === 0 && (
          <div className={sectionStyles.stateCompact}>
            <Briefcase className="h-6 w-6 text-[var(--color-text-muted)] opacity-50" aria-hidden="true" />
            <div className={sectionStyles.stateTitle}>You haven't created a portfolio yet</div>
            <p className={sectionStyles.stateDesc}>
              Create your first portfolio to organize investments and currencies.
            </p>
            <Link to="/portfolios/new">
              <Button
                size="sm"
                className="bg-[var(--color-brand-primary)] text-[var(--color-text-inverse)] hover:bg-[var(--color-brand-primary-hover)] mt-1"
              >
                <Plus className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" /> Create Portfolio
              </Button>
            </Link>
          </div>
        )}

        {/* Recent Portfolios List */}
        {overview && overview.portfolio_count > 0 && (
          <div className={styles.portfolioList}>
            {overview.recent_portfolios.map((portfolio) => (
              <Link
                key={portfolio.id}
                to={`/portfolios/${portfolio.id}`}
                className={`${styles.portfolioRow} group`}
              >
                <div className="min-w-0 pr-3">
                  <div className={sectionStyles.rowPrimary}>{portfolio.name}</div>
                  <div className={sectionStyles.rowSecondary}>
                    <Calendar className="h-3 w-3" aria-hidden="true" />
                    <span>Created {formatDate(portfolio.created_at)}</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className={styles.portfolioCurrencyBadge}>{portfolio.base_currency}</span>
                  <ArrowRight
                    className="h-3.5 w-3.5 text-[var(--color-text-muted)] group-hover:text-[var(--color-brand-primary)] transition-colors"
                    aria-hidden="true"
                  />
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
