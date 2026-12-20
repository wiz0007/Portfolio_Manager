import React, { useMemo, useState } from 'react';
import {
  AlertCircle,
  BarChart3,
  Coins,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  TrendingUp,
} from 'lucide-react';
import { useRemoveWatchlistItem, useWatchlist } from '../hooks/useWatchlist';
import { WatchlistTable } from '../components/WatchlistTable';
import { WatchlistEmptyState } from '../components/WatchlistEmptyState';
import { AddToWatchlistModal } from '../components/AddToWatchlistModal';
import { Dialog } from '@/design-system/components/Dialog/Dialog';
import { Button } from '@/shared/ui/Button';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from './WatchlistPage.module.css';

const ASSET_CLASS_META: Record<string, { label: string; icon: React.ComponentType<{ className?: string }> }> = {
  ALL: { label: 'All', icon: Layers },
  EQUITY: { label: 'Stocks', icon: TrendingUp },
  MUTUAL_FUND: { label: 'Mutual Funds', icon: Layers },
  CRYPTO: { label: 'Cryptocurrencies', icon: Coins },
  INDEX: { label: 'Indices', icon: BarChart3 },
};

export const WatchlistPage: React.FC = () => {
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedAssetClass, setSelectedAssetClass] = useState<string>('ALL');
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [removingTarget, setRemovingTarget] = useState<{ id: string; symbol: string } | null>(null);

  const { data: watchlistItems = [], isLoading, isError, refetch, isFetching } = useWatchlist();
  const removeMutation = useRemoveWatchlistItem();

  const summaryMetrics = useMemo(() => {
    let gainers = 0;
    let losers = 0;
    let alerts = 0;

    watchlistItems.forEach((item) => {
      if (item.target_price) alerts += 1;
      const pct = item.market_data.movement?.change_percent;
      if (pct) {
        const val = parseFloat(pct);
        if (val > 0) gainers += 1;
        else if (val < 0) losers += 1;
      }
    });

    return { total: watchlistItems.length, gainers, losers, alerts };
  }, [watchlistItems]);

  const assetClassTabs = useMemo(() => {
    const counts: Record<string, number> = { ALL: watchlistItems.length };
    watchlistItems.forEach((item) => {
      const ac = item.instrument.asset_class;
      if (ac) counts[ac] = (counts[ac] || 0) + 1;
    });
    return Object.entries(counts).map(([key, count]) => ({
      key,
      label: ASSET_CLASS_META[key]?.label || key.replace(/_/g, ' '),
      icon: ASSET_CLASS_META[key]?.icon || Layers,
      count,
    }));
  }, [watchlistItems]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return watchlistItems.filter((item) => {
      const inst = item.instrument;
      const matchesSearch =
        !q || inst.symbol.toLowerCase().includes(q) || inst.name.toLowerCase().includes(q);
      const matchesClass =
        selectedAssetClass === 'ALL' || inst.asset_class === selectedAssetClass;
      return matchesSearch && matchesClass;
    });
  }, [watchlistItems, searchQuery, selectedAssetClass]);

  const handleRemove = (id: string, symbol: string) => {
    setRemovingTarget({ id, symbol });
  };

  const handleConfirmRemove = () => {
    if (!removingTarget) return;
    const { id } = removingTarget;
    setRemovingId(id);
    removeMutation.mutate(id, {
      onSettled: () => {
        setRemovingId(null);
        setRemovingTarget(null);
      },
    });
  };

  return (
    <div className={styles.page}>
      {/* Command Bar: Content-Fitted KPI Summary + Compact Actions */}
      <div className={styles.commandBar}>
        {watchlistItems.length > 0 ? (
          <div className={sectionStyles.kpiStrip}>
            <div className={`${sectionStyles.kpiSegment} ${sectionStyles.kpiSegmentPrimary}`}>
              <span className={sectionStyles.kpiLabel}>Watched</span>
              <div className={sectionStyles.kpiValueRow}>
                <span className={sectionStyles.kpiValuePrimary}>{summaryMetrics.total}</span>
              </div>
            </div>

            <div className={sectionStyles.kpiSegment}>
              <span className={sectionStyles.kpiLabel}>24h Gainers</span>
              <div className={sectionStyles.kpiValueRow}>
                <span className={`${sectionStyles.kpiValue} ${sectionStyles.kpiValuePositive}`}>
                  {summaryMetrics.gainers}
                </span>
              </div>
            </div>

            <div className={sectionStyles.kpiSegment}>
              <span className={sectionStyles.kpiLabel}>24h Decliners</span>
              <div className={sectionStyles.kpiValueRow}>
                <span className={`${sectionStyles.kpiValue} ${sectionStyles.kpiValueNegative}`}>
                  {summaryMetrics.losers}
                </span>
              </div>
            </div>

            <div className={sectionStyles.kpiSegment}>
              <span className={sectionStyles.kpiLabel}>Price Targets</span>
              <div className={sectionStyles.kpiValueRow}>
                <span className={sectionStyles.kpiValue}>{summaryMetrics.alerts}</span>
              </div>
            </div>
          </div>
        ) : (
          <div />
        )}

        <div className={styles.commandActions}>
          <Button
            variant="outline"
            size="sm"
            onClick={() => refetch()}
            disabled={isFetching}
            leftIcon={<RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} />}
            title="Refresh prices"
          >
            Refresh
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={() => setIsAddModalOpen(true)}
            leftIcon={<Plus className="h-3.5 w-3.5" />}
          >
            Instrument
          </Button>
        </div>
      </div>

      {/* Main Content Area */}
      {isLoading ? (
        <div className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
          <Loader2 className="h-6 w-6 animate-spin text-[var(--color-brand-primary)]" aria-hidden="true" />
          <p className={sectionStyles.stateDesc}>Resolving latest verified market prices...</p>
        </div>
      ) : isError ? (
        <div className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
          <AlertCircle className="h-7 w-7 text-[var(--color-negative-text)]" aria-hidden="true" />
          <h2 className={sectionStyles.stateTitle}>Failed to load watchlist</h2>
          <p className={sectionStyles.stateDesc}>
            Unable to connect to the market-data price resolver. Please check your connection.
          </p>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      ) : watchlistItems.length === 0 ? (
        <WatchlistEmptyState onAddClick={() => setIsAddModalOpen(true)} />
      ) : (
        <>
          {/* Underlined Category Tabs matching Markets */}
          {assetClassTabs.length > 2 && (
            <nav aria-label="Watchlist Categories" className={styles.categoryNav}>
              {assetClassTabs.map((tab) => {
                const Icon = tab.icon;
                const active = selectedAssetClass === tab.key;
                return (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setSelectedAssetClass(tab.key)}
                    className={`${styles.categoryTab} ${
                      active ? styles.categoryTabActive : ''
                    }`.trim()}
                  >
                    <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{tab.label}</span>
                    <span className={styles.categoryCount}>{tab.count}</span>
                  </button>
                );
              })}
            </nav>
          )}

          {/* Search & Count Toolbar matching Markets */}
          <div className={styles.toolbarRow}>
            <div className={styles.inlineFilterWrap}>
              <Search className={styles.inlineFilterIcon} aria-hidden="true" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter by symbol or name..."
                aria-label="Filter by symbol or name..."
                className={styles.inlineFilterInput}
              />
            </div>

            <div className={styles.countMeta}>
              Showing {filteredItems.length} of {watchlistItems.length}
            </div>
          </div>

          {filteredItems.length === 0 ? (
            <WatchlistEmptyState
              onAddClick={() => setIsAddModalOpen(true)}
              isFiltered={true}
              onClearFilter={() => {
                setSearchQuery('');
                setSelectedAssetClass('ALL');
              }}
            />
          ) : (
            <WatchlistTable
              items={filteredItems}
              onRemove={handleRemove}
              isRemoving={removingId}
            />
          )}
        </>
      )}

      {isAddModalOpen && (
        <AddToWatchlistModal
          isOpen={isAddModalOpen}
          onClose={() => setIsAddModalOpen(false)}
        />
      )}

      <Dialog
        isOpen={Boolean(removingTarget)}
        onClose={() => {
          if (!removeMutation.isPending) setRemovingTarget(null);
        }}
        title={removingTarget ? `Remove ${removingTarget.symbol}?` : 'Remove Instrument'}
        description="This stops watchlist tracking and price alerts for this instrument."
        maxWidth="sm"
        footer={
          <>
            <Button
              type="button"
              variant="secondary"
              onClick={() => setRemovingTarget(null)}
              disabled={removeMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="danger"
              onClick={handleConfirmRemove}
              disabled={removeMutation.isPending}
            >
              {removeMutation.isPending ? 'Removing...' : 'Remove'}
            </Button>
          </>
        }
      >
        <p className="text-sm text-[var(--color-text-secondary)]">
          Are you sure you want to remove <strong>{removingTarget?.symbol}</strong> from your watchlist? You can add it again later from the catalogue.
        </p>
      </Dialog>
    </div>
  );
};
