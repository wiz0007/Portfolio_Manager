import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ChevronRight,
  ClipboardList,
  Coins,
  FileQuestion,
  Layers,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';
import { InstrumentSearch } from '../components/InstrumentSearch';
import { OperatorWorklistPanel } from '../components/OperatorWorklistPanel';
import { InstrumentRequestsQueue } from '../components/InstrumentRequestsQueue';
import { useMarketOverview } from '../hooks/useMarketOverview';
import { Instrument } from '../types';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from './MarketOverviewPage.module.css';

type MarketCategoryTab = 'stocks' | 'mutual-funds' | 'crypto';

const formatMarketPrice = (price: string | null | undefined, currency = 'INR'): string => {
  if (price == null || price === '') return '—';
  const num = parseFloat(price);
  if (Number.isNaN(num)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    maximumFractionDigits: num < 1 && num > 0 ? 4 : 2,
  }).format(num);
};

const formatCompactMetric = (raw: string | null | undefined): string => {
  if (!raw) return '';
  if (/[^\d.,-]/.test(raw.trim())) return raw;
  const num = parseFloat(raw);
  if (!Number.isFinite(num) || num <= 0) return raw;
  if (num >= 1e12) return `₹${(num / 1e12).toFixed(1)}T`;
  if (num >= 1e9) return `₹${(num / 1e9).toFixed(1)}B`;
  if (num >= 1e7) return `₹${(num / 1e7).toFixed(1)}Cr`;
  if (num >= 1e5) return `₹${(num / 1e5).toFixed(1)}L`;
  return `₹${Math.round(num).toLocaleString('en-IN')}`;
};

const formatChangePct = (changePct: string | null | undefined): { text: string; isPositive: boolean } | null => {
  if (changePct == null || changePct === '') return null;
  const num = parseFloat(changePct);
  if (Number.isNaN(num)) return null;
  const isPositive = num >= 0;
  return {
    text: `${isPositive ? '+' : ''}${num.toFixed(2)}%`,
    isPositive,
  };
};

const resolveInitialTab = (tabParam: string | null): MarketCategoryTab => {
  if (tabParam === 'mutual-funds' || tabParam === 'crypto' || tabParam === 'stocks') {
    return tabParam;
  }
  return 'stocks';
};

export const MarketOverviewPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedInstrumentId = searchParams.get('instrument');
  const activeTab = resolveInitialTab(searchParams.get('tab'));

  const [viewMode, setViewMode] = useState<'OVERVIEW' | 'WORKLIST' | 'REQUESTS'>('OVERVIEW');

  const {
    data: overview,
    isLoading: isLoadingOverview,
    isError: isOverviewError,
    error: overviewError,
    refetch: refetchOverview,
  } = useMarketOverview();

  // Preserve deep-link compatibility for /markets?instrument=<uuid>
  useEffect(() => {
    if (requestedInstrumentId) {
      navigate(`/markets/${requestedInstrumentId}`, { replace: true });
    }
  }, [requestedInstrumentId, navigate]);

  const handleCategoryChange = (tab: MarketCategoryTab) => {
    setSearchParams({ tab }, { replace: true });
  };

  const handleSelectInstrument = (instrumentId: string) => {
    navigate(`/markets/${instrumentId}`);
  };

  const handleSelectFromSearch = (inst: Instrument) => {
    navigate(`/markets/${inst.id}`);
  };

  const renderTickerChips = (isClone = false) =>
    overview?.indices?.map((idx) => {
      const change = formatChangePct(idx.change_percent);
      return (
        <button
          key={`${isClone ? 'clone-' : ''}${idx.id}`}
          type="button"
          tabIndex={isClone ? -1 : undefined}
          onClick={() => handleSelectInstrument(idx.id)}
          className={styles.tickerItem}
        >
          <span className={styles.tickerSymbol}>{idx.symbol}</span>
          <span className={styles.tickerPrice}>{formatMarketPrice(idx.price, 'INR')}</span>
          {change && (
            <span className={change.isPositive ? styles.deltaPositive : styles.deltaNegative}>
              {change.text}
            </span>
          )}
        </button>
      );
    });

  const activeRows =
    activeTab === 'stocks'
      ? overview?.equities ?? []
      : activeTab === 'mutual-funds'
        ? overview?.mutual_funds ?? []
        : overview?.cryptocurrencies ?? [];

  const activeColumnLabel =
    activeTab === 'stocks'
      ? 'Stock'
      : activeTab === 'mutual-funds'
        ? 'Mutual Fund Scheme'
        : 'Cryptocurrency';

  const activePriceLabel =
    activeTab === 'mutual-funds' ? 'NAV · Chg' : activeTab === 'crypto' ? 'Price · 24h' : 'Price · Chg';

  const emptyMessage =
    activeTab === 'stocks'
      ? 'No equity instruments loaded.'
      : activeTab === 'mutual-funds'
        ? 'No mutual fund instruments loaded.'
        : 'No cryptocurrency instruments loaded.';

  return (
    <div className={styles.page}>
      {/* Top Command Bar */}
      <div className={styles.commandBar}>
        <div className={sectionStyles.segmentedGroup} role="group" aria-label="Market sections">
          <button
            type="button"
            onClick={() => setViewMode('OVERVIEW')}
            className={`${sectionStyles.segmentedBtn} ${
              viewMode === 'OVERVIEW' ? sectionStyles.segmentedBtnActive : ''
            }`.trim()}
          >
            <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Overview</span>
          </button>

          <button
            type="button"
            onClick={() => setViewMode('WORKLIST')}
            className={`${sectionStyles.segmentedBtn} ${
              viewMode === 'WORKLIST' ? sectionStyles.segmentedBtnActive : ''
            }`.trim()}
          >
            <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Worklist</span>
          </button>

          <button
            type="button"
            onClick={() => setViewMode('REQUESTS')}
            className={`${sectionStyles.segmentedBtn} ${
              viewMode === 'REQUESTS' ? sectionStyles.segmentedBtnActive : ''
            }`.trim()}
          >
            <FileQuestion className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Requests</span>
          </button>
        </div>

        <div className={styles.searchWrap}>
          <InstrumentSearch onSelect={handleSelectFromSearch} />
        </div>
      </div>

      {viewMode === 'WORKLIST' && <OperatorWorklistPanel />}
      {viewMode === 'REQUESTS' && <InstrumentRequestsQueue />}

      {viewMode === 'OVERVIEW' && (
        <>
          {isOverviewError && (
            <div className="p-3 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-400 flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>Failed to load market overview: {String(overviewError)}</span>
              </div>
              <button
                type="button"
                onClick={() => refetchOverview()}
                className="underline hover:text-rose-300 font-semibold"
              >
                Retry
              </button>
            </div>
          )}

          {/* Moving Benchmark Indices Ticker Strip */}
          {overview?.indices && overview.indices.length > 0 && (
            <section aria-label="Benchmark Indices Ticker" className={styles.tickerBar}>
              <span className={styles.tickerLabel}>Indices</span>

              <div className={styles.tickerViewport}>
                <div className={styles.tickerTrack}>
                  {renderTickerChips(false)}
                  <div className={`flex items-center gap-2 ${styles.tickerClone}`} aria-hidden="true">
                    {renderTickerChips(true)}
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => refetchOverview()}
                disabled={isLoadingOverview}
                aria-label="Refresh indices"
                title="Refresh market overview"
                className={styles.tickerRefreshBtn}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isLoadingOverview ? 'animate-spin' : ''}`} aria-hidden="true" />
              </button>
            </section>
          )}

          {/* Category Switcher Bar: Stocks | Mutual Funds | Cryptocurrencies */}
          <nav className={styles.categoryNav} aria-label="Asset categories">
            <button
              type="button"
              onClick={() => handleCategoryChange('stocks')}
              className={`${styles.categoryTab} ${activeTab === 'stocks' ? styles.categoryTabActive : ''}`.trim()}
            >
              <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Stocks</span>
              <span className={styles.categoryCount}>{overview?.equities?.length ?? 0}</span>
            </button>

            <button
              type="button"
              onClick={() => handleCategoryChange('mutual-funds')}
              className={`${styles.categoryTab} ${
                activeTab === 'mutual-funds' ? styles.categoryTabActive : ''
              }`.trim()}
            >
              <Layers className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Mutual Funds</span>
              <span className={styles.categoryCount}>{overview?.mutual_funds?.length ?? 0}</span>
            </button>

            <button
              type="button"
              onClick={() => handleCategoryChange('crypto')}
              className={`${styles.categoryTab} ${activeTab === 'crypto' ? styles.categoryTabActive : ''}`.trim()}
            >
              <Coins className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Cryptocurrencies</span>
              <span className={styles.categoryCount}>{overview?.cryptocurrencies?.length ?? 0}</span>
            </button>
          </nav>

          {/* Switched Full-Width Instrument Directory */}
          <section className={styles.listCard} aria-label={activeColumnLabel}>
            {isLoadingOverview && !overview ? (
              <div className="p-8 text-center text-xs text-[var(--color-text-muted)] animate-pulse">
                Loading market directory...
              </div>
            ) : activeRows.length > 0 ? (
              <table className={styles.marketTable}>
                <thead>
                  <tr>
                    <th>{activeColumnLabel}</th>
                    <th className={styles.thRight}>{activePriceLabel}</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRows.map((item) => {
                    const change = formatChangePct(item.change_percent);
                    const exchangeLabel =
                      item.exchange ||
                      (activeTab === 'mutual-funds'
                        ? 'AMFI'
                        : activeTab === 'crypto'
                          ? 'CRYPTO'
                          : '');

                    return (
                      <tr
                        key={item.id}
                        tabIndex={0}
                        onClick={() => handleSelectInstrument(item.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            handleSelectInstrument(item.id);
                          }
                        }}
                        className={styles.marketRow}
                      >
                        <td className={styles.tableCell}>
                          <div className={styles.rowTitleLine}>
                            <span className={styles.rowSymbol}>{item.symbol}</span>
                            {exchangeLabel && <span className={styles.rowExchange}>{exchangeLabel}</span>}
                          </div>
                          <div className={styles.rowName}>{item.name}</div>
                          {(item.plan_type || item.option_type || item.market_cap || item.volume_24h) && (
                            <div className={styles.rowTags}>
                              {item.plan_type && <span className={styles.rowTag}>{item.plan_type}</span>}
                              {item.option_type && <span className={styles.rowTag}>{item.option_type}</span>}
                              {item.market_cap && (
                                <span className={styles.rowTag}>
                                  MCap: {formatCompactMetric(item.market_cap)}
                                </span>
                              )}
                              {item.volume_24h && (
                                <span className={styles.rowTag}>
                                  Vol: {formatCompactMetric(item.volume_24h)}
                                </span>
                              )}
                            </div>
                          )}
                        </td>

                        <td className={styles.tableCellRight}>
                          <div className={styles.rightCluster}>
                            <div className={styles.priceChgWrap}>
                              <span className={styles.rowPrice}>{formatMarketPrice(item.price, 'INR')}</span>
                              {change ? (
                                <span className={change.isPositive ? styles.deltaPositive : styles.deltaNegative}>
                                  {change.text}
                                </span>
                              ) : (
                                <span className={styles.deltaMuted}>—</span>
                              )}
                            </div>
                            <ChevronRight className={styles.rowChevron} aria-hidden="true" />
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            ) : (
              <div className="p-8 text-xs text-[var(--color-text-muted)] text-center">
                {emptyMessage}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
};
