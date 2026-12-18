import React from 'react';
import { Eye, Plus, Search } from 'lucide-react';
import { Button } from '@/shared/ui/Button';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';

interface WatchlistEmptyStateProps {
  onAddClick: () => void;
  isFiltered?: boolean;
  onClearFilter?: () => void;
}

export const WatchlistEmptyState: React.FC<WatchlistEmptyStateProps> = ({
  onAddClick,
  isFiltered = false,
  onClearFilter,
}) => {
  if (isFiltered) {
    return (
      <section className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
        <Search className="h-6 w-6 text-[var(--color-text-muted)] opacity-60" aria-hidden="true" />
        <h3 className={sectionStyles.stateTitle}>No matching watchlist items</h3>
        <p className={sectionStyles.stateDesc}>
          No instruments in your watchlist match the current search or category filter.
        </p>
        {onClearFilter && (
          <Button variant="outline" size="sm" onClick={onClearFilter}>
            Clear Filters
          </Button>
        )}
      </section>
    );
  }

  return (
    <section className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
      <Eye className="h-7 w-7 text-[var(--color-brand-primary)]" aria-hidden="true" />
      <h3 className={sectionStyles.stateTitle}>Your watchlist is empty</h3>
      <p className={sectionStyles.stateDesc}>
        Track stocks, mutual funds, cryptocurrencies, and indices with live market prices before investing.
      </p>
      <Button
        variant="primary"
        size="sm"
        onClick={onAddClick}
        leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
      >
        Add Instrument to Watchlist
      </Button>
    </section>
  );
};
