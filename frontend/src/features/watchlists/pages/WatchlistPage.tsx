import React, { useState, useMemo } from 'react';
import {
  Plus,
  Search,
  Loader2,
  RefreshCw,
  AlertCircle,
} from 'lucide-react';
import { useWatchlist, useRemoveWatchlistItem } from '../hooks/useWatchlist';
import { WatchlistTable } from '../components/WatchlistTable';
import { WatchlistCard } from '../components/WatchlistCard';
import { WatchlistEmptyState } from '../components/WatchlistEmptyState';
import { AddToWatchlistModal } from '../components/AddToWatchlistModal';
import { Button } from '@/shared/ui/Button';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';

export const WatchlistPage: React.FC = () => {
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedAssetClass, setSelectedAssetClass] = useState<string>('ALL');
  const [removingId, setRemovingId] = useState<string | null>(null);

  const { data: watchlistItems = [], isLoading, isError, refetch, isFetching } = useWatchlist();
  const removeMutation = useRemoveWatchlistItem();

  // Summary Metrics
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

  // Unique Asset Classes
  const assetClasses = useMemo(() => {
    const set = new Set<string>();
    watchlistItems.forEach((item) => {
      if (item.instrument.asset_class) {
        set.add(item.instrument.asset_class);
      }
    });
    return ['ALL', ...Array.from(set)];
  }, [watchlistItems]);

  // Filtered Items
  const filteredItems = useMemo(() => {
    return watchlistItems.filter((item) => {
      const inst = item.instrument;
      const matchesSearch =
        !searchQuery.trim() ||
        inst.symbol.toLowerCase().includes(searchQuery.toLowerCase()) ||
        inst.name.toLowerCase().includes(searchQuery.toLowerCase());

      const matchesClass =
        selectedAssetClass === 'ALL' || inst.asset_class === selectedAssetClass;

      return matchesSearch && matchesClass;
    });
  }, [watchlistItems, searchQuery, selectedAssetClass]);

  const handleRemove = (id: string, symbol: string) => {
    if (window.confirm(`Are you sure you want to remove ${symbol} from your watchlist?`)) {
      setRemovingId(id);
      removeMutation.mutate(id, {
        onSettled: () => setRemovingId(null),
      });
    }
  };

  return (
    <div className="space-y-4 min-w-0">
      {/* Slim Command Bar (navbar already renders "Watchlist") */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--color-border-subtle)]">
        <div className="flex flex-wrap items-center gap-2 flex-1 min-w-0">
          {watchlistItems.length > 0 && (
            <div className="relative flex-1 min-w-[12rem] max-w-xs">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[var(--color-text-muted)] pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter by symbol or name..."
                className="w-full h-9 pl-8 pr-3 rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] text-xs focus:outline-none focus:ring-2 focus:ring-[var(--color-focus-ring)]"
              />
            </div>
          )}

          {assetClasses.length > 2 && (
            <div className={sectionStyles.filterRail}>
              {assetClasses.map((ac) => (
                <button
                  key={ac}
                  type="button"
                  onClick={() => setSelectedAssetClass(ac)}
                  className={`${sectionStyles.filterChip} ${
                    selectedAssetClass === ac ? sectionStyles.filterChipActive : ''
                  }`.trim()}
                >
                  {ac}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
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

      {/* Unified Content-Fitted KPI Strip */}
      {watchlistItems.length > 0 && (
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
      )}

      {/* Main Content Area */}
      {isLoading ? (
        <div className="rounded-2xl border border-theme-border bg-theme-surface p-12 text-center flex flex-col items-center justify-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-theme-primary" />
          <p className="text-sm text-theme-text-muted">Resolving latest verified market prices...</p>
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-8 text-center text-rose-400 space-y-3">
          <AlertCircle className="h-8 w-8 mx-auto" />
          <h3 className="text-base font-semibold">Failed to load watchlist</h3>
          <p className="text-xs text-rose-300 max-w-md mx-auto">
            Unable to connect to the market-data price resolver. Please check your connection.
          </p>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      ) : watchlistItems.length === 0 ? (
        <WatchlistEmptyState onAddClick={() => setIsAddModalOpen(true)} />
      ) : filteredItems.length === 0 ? (
        <WatchlistEmptyState
          onAddClick={() => setIsAddModalOpen(true)}
          isFiltered={true}
          onClearFilter={() => {
            setSearchQuery('');
            setSelectedAssetClass('ALL');
          }}
        />
      ) : (
        <>
          {/* Desktop Table View */}
          <div className="hidden md:block">
            <WatchlistTable
              items={filteredItems}
              onRemove={handleRemove}
              isRemoving={removingId}
            />
          </div>

          {/* Mobile Card List View */}
          <div className="grid grid-cols-1 gap-3 md:hidden">
            {filteredItems.map((item) => (
              <WatchlistCard
                key={item.id}
                item={item}
                onRemove={handleRemove}
                isRemoving={removingId === item.id}
              />
            ))}
          </div>
        </>
      )}

      {/* Add to Watchlist Modal */}
      <AddToWatchlistModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
      />
    </div>
  );
};
