import React, { useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, Eye, Plus, Trash2 } from 'lucide-react';
import { marketDataApi } from '../api/marketDataApi';
import { MutualFundCompositionSection } from '../components/MutualFundCompositionSection';
import { PriceChart } from '../components/PriceChart';
import { useMarketHistory } from '../hooks/useMarketHistory';
import { formatCompactMetric, formatMarketCapTier } from '@/shared/utils/formatters';
import {
  useAddWatchlistItem,
  useRemoveWatchlistItem,
  useWatchlist,
} from '@/features/watchlists/hooks/useWatchlist';
import { Button } from '@/shared/ui/Button';
import styles from './MarketInstrumentDetailPage.module.css';

export const MarketInstrumentDetailPage: React.FC = () => {
  const { id = '' } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [selectedRange, setSelectedRange] = useState<string>('3M');

  const {
    data: instrument,
    isLoading: isLoadingInstrument,
    isError: isInstrumentError,
  } = useQuery({
    queryKey: ['market-instrument-detail', id],
    queryFn: () => marketDataApi.getInstrument(id),
    enabled: Boolean(id),
  });

  const { data: quote } = useQuery({
    queryKey: ['market-instrument-quote', id],
    queryFn: () => marketDataApi.getQuote(id),
    enabled: Boolean(id),
  });

  const { data: historyResponse, isLoading: isLoadingHistory } = useMarketHistory({
    instrumentId: id,
    range: selectedRange,
    priceType:
      instrument?.asset_class === 'MUTUAL_FUND'
        ? 'NAV'
        : instrument?.asset_class === 'INDEX'
          ? 'CLOSE'
          : instrument?.asset_class === 'COMMODITY'
            ? 'INDICATIVE_VALUATION'
            : 'LTP',
    enabled: Boolean(id && instrument),
  });

  const { data: watchlistItems = [] } = useWatchlist();
  const existingWatchlistItem = useMemo(
    () => watchlistItems.find((item) => item.instrument.id === id),
    [watchlistItems, id]
  );
  const addWatchlist = useAddWatchlistItem();
  const removeWatchlist = useRemoveWatchlistItem();
  const isTogglingWatchlist = addWatchlist.isPending || removeWatchlist.isPending;

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate('/markets');
    }
  };

  const handleWatchlistToggle = () => {
    if (!instrument) return;
    if (existingWatchlistItem) {
      removeWatchlist.mutate(existingWatchlistItem.id);
    } else {
      addWatchlist.mutate({ instrument_id: instrument.id });
    }
  };

  const handleAddToPortfolio = () => {
    if (!instrument) return;
    const mapping: Record<string, { category: string; type: string }> = {
      MUTUAL_FUND: { category: 'mutual_funds', type: 'mutual_fund' },
      COMMODITY: { category: 'gold', type: 'physical_gold' },
      CRYPTO: { category: 'crypto', type: 'cryptocurrency' },
      FIXED_INCOME: { category: 'fixed_income', type: 'bond_holding' },
      REAL_ESTATE: { category: 'real_estate', type: 'residential_property' },
      CASH_EQUIVALENT: { category: 'cash', type: 'savings_account' },
      EQUITY: { category: 'equity', type: 'listed_stock' },
    };
    const { category, type } = mapping[instrument.asset_class] ?? mapping.EQUITY;

    const query = new URLSearchParams({
      category,
      type,
      symbol: instrument.symbol,
      name: instrument.name,
      instrument_id: instrument.id,
    });
    navigate(`/investments/new?${query.toString()}`);
  };

  if (isLoadingInstrument) {
    return (
      <div className={styles.page}>
        <div className="p-10 text-center text-xs text-[var(--color-text-muted)] animate-pulse">
          Loading market instrument...
        </div>
      </div>
    );
  }

  if (isInstrumentError || !instrument) {
    return (
      <div className={styles.page}>
        <div className={styles.identityCard}>
          <p className="text-sm font-semibold text-[var(--color-text-primary)] m-0">
            Instrument not found
          </p>
          <p className="text-xs text-[var(--color-text-muted)] m-0">
            This instrument may be inactive or unavailable.
          </p>
          <div>
            <Button size="sm" variant="outline" onClick={() => navigate('/markets')}>
              Back to Markets
            </Button>
          </div>
        </div>
      </div>
    );
  }

  const historyPoints = historyResponse?.points ?? [];

  return (
    <div className={styles.page}>
      <div className={styles.topBar}>
        <button type="button" onClick={handleBack} className={styles.backBtn} aria-label="Back to Markets">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span className="hidden sm:inline">Back to Markets</span>
          <span className="sm:hidden">Back</span>
        </button>

        <div className={styles.actionRow}>
          <Button
            size="sm"
            variant="outline"
            onClick={handleWatchlistToggle}
            disabled={isTogglingWatchlist}
            leftIcon={
              existingWatchlistItem ? (
                <Trash2 className="h-3.5 w-3.5 text-rose-400" aria-hidden="true" />
              ) : (
                <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              )
            }
          >
            {existingWatchlistItem ? 'In Watchlist' : 'Watchlist'}
          </Button>

          <Button
            size="sm"
            onClick={handleAddToPortfolio}
            leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Portfolio
          </Button>
        </div>
      </div>

      {/* Primary Focus: Identity + Interactive Chart with Y-Axis */}
      <div className={styles.identityCard}>
        <div className={styles.identityHeader}>
          <div className="min-w-0 flex-1">
            <div className={styles.symbolRow}>
              <span className={styles.symbolText}>{instrument.symbol}</span>
              {instrument.exchange && <span className={styles.badgePill}>{instrument.exchange}</span>}
              <span className={styles.classPill}>{instrument.asset_class}</span>
            </div>
            <h2 className={styles.instrumentTitle}>{instrument.name}</h2>
          </div>
        </div>

        <PriceChart
          points={historyPoints}
          symbol={instrument.symbol}
          currency={instrument.currency}
          selectedRange={selectedRange}
          onRangeChange={setSelectedRange}
          fallbackPrice={quote?.price ?? null}
          fallbackTimestamp={quote?.timestamp ?? null}
          isLoading={isLoadingHistory}
          frameless
        />
      </div>

      {/* Secondary Focus: Instrument Specifications & Reference Metadata */}
      <section className={styles.specsCard} aria-label="Instrument Details">
        <h2 className={styles.specsHeading}>Instrument Specifications</h2>
        <div className={styles.specsGrid}>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Asset Class</span>
            <span className={styles.specValue}>{instrument.asset_class}</span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>ISIN / Scheme</span>
            <span className={styles.specValue}>
              {instrument.isin || instrument.scheme_code || '—'}
            </span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Currency</span>
            <span className={styles.specValue}>{instrument.currency || 'INR'}</span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Market Cap</span>
            <span className={styles.specValue}>
              {formatCompactMetric(instrument.reference_data?.market_cap, true, '—')}
            </span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Market Cap Tier</span>
            <span className={styles.specValue}>
              {formatMarketCapTier(instrument.reference_data?.market_cap_category) || '—'}
            </span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Sector</span>
            <span className={styles.specValue}>
              {instrument.reference_data?.sector || '—'}
            </span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Industry</span>
            <span className={styles.specValue}>
              {instrument.reference_data?.industry || '—'}
            </span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Lot / Tick</span>
            <span className={styles.specValue}>
              {instrument.reference_data?.lot_size || 1} / ₹
              {instrument.reference_data?.tick_size || '0.05'}
            </span>
          </div>
          <div className={styles.specBox}>
            <span className={styles.specLabel}>Feed Source</span>
            <span className={styles.specValue}>{quote?.provider || '—'}</span>
          </div>
        </div>
      </section>

      {instrument.asset_class === 'MUTUAL_FUND' && (
        <MutualFundCompositionSection
          composition={instrument.composition ?? instrument.reference_data?.details?.composition ?? null}
        />
      )}
    </div>
  );
};
