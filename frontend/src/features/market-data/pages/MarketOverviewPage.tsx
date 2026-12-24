import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Coins,
  FileQuestion,
  Layers,
  Search,
  TrendingUp,
} from 'lucide-react';
import { InstrumentSearch } from '../components/InstrumentSearch';
import { OperatorWorklistPanel } from '../components/OperatorWorklistPanel';
import { InstrumentRequestsQueue } from '../components/InstrumentRequestsQueue';
import { DirectoryAssetClass, useMarketDirectory } from '../hooks/useMarketDirectory';
import { useMarketOverview } from '../hooks/useMarketOverview';
import {
  Instrument,
  MarketCapFilter,
  MarketDirectorySort,
  MarketOverviewItem,
  TopMoverItem,
} from '../types';
import { formatCompactMetric, formatMarketCapTier } from '@/shared/utils/formatters';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from './MarketOverviewPage.module.css';

type MarketCategoryTab = 'stocks' | 'mutual-funds' | 'crypto' | 'indices';

const TAB_TO_ASSET_CLASS: Record<MarketCategoryTab, DirectoryAssetClass> = {
  stocks: 'EQUITY',
  'mutual-funds': 'MUTUAL_FUND',
  crypto: 'CRYPTO',
  indices: 'INDEX',
};

const PAGE_SIZE = 25;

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
  if (tabParam === 'mutual-funds' || tabParam === 'crypto' || tabParam === 'indices' || tabParam === 'stocks') {
    return tabParam;
  }
  return 'stocks';
};

const resolveInitialPage = (pageParam: string | null): number => {
  const parsed = Number(pageParam);
  return Number.isInteger(parsed) && parsed >= 1 ? parsed : 1;
};

const resolveInitialCapFilter = (capParam: string | null): MarketCapFilter => {
  if (
    capParam === 'LARGE_CAP' ||
    capParam === 'MID_CAP' ||
    capParam === 'SMALL_CAP' ||
    capParam === 'MICRO_CAP'
  ) {
    return capParam;
  }
  return 'ALL';
};

const resolveInitialSort = (sortParam: string | null, tab: MarketCategoryTab): MarketDirectorySort => {
  if (sortParam === 'market_cap_desc' || sortParam === 'market_cap_asc' || sortParam === 'symbol_asc') {
    return sortParam;
  }
  return tab === 'crypto' || tab === 'stocks' ? 'market_cap_desc' : 'symbol_asc';
};

export const MarketOverviewPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedInstrumentId = searchParams.get('instrument');
  const activeTab = resolveInitialTab(searchParams.get('tab'));
  const currentPage = resolveInitialPage(searchParams.get('page'));
  const activeAssetClass = TAB_TO_ASSET_CLASS[activeTab];
  const supportsMarketCapControls = activeTab === 'stocks' || activeTab === 'crypto';
  const marketCapFilter = supportsMarketCapControls ? resolveInitialCapFilter(searchParams.get('cap')) : 'ALL';
  const sortOrder = resolveInitialSort(searchParams.get('sort'), activeTab);

  const [viewMode, setViewMode] = useState<'OVERVIEW' | 'WORKLIST' | 'REQUESTS'>('OVERVIEW');
  const [tableFilter, setTableFilter] = useState<string>('');
  const [debouncedFilter, setDebouncedFilter] = useState<string>('');

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedFilter(tableFilter.trim());
    }, 220);
    return () => window.clearTimeout(timer);
  }, [tableFilter]);

  const {
    data: overview,
  } = useMarketOverview({ enabled: viewMode === 'OVERVIEW' });

  const {
    data: directory,
    isLoading: isLoadingDirectory,
    isFetching: isFetchingDirectory,
    isError: isDirectoryError,
    error: directoryError,
    refetch: refetchDirectory,
  } = useMarketDirectory({
    assetClass: activeAssetClass,
    page: currentPage,
    pageSize: PAGE_SIZE,
    search: debouncedFilter,
    sort: supportsMarketCapControls ? sortOrder : undefined,
    marketCapCategory: supportsMarketCapControls ? marketCapFilter : 'ALL',
    enabled: viewMode === 'OVERVIEW',
  });

  // Preserve deep-link compatibility for /markets?instrument=<uuid>
  useEffect(() => {
    if (requestedInstrumentId) {
      navigate(`/markets/${requestedInstrumentId}`, { replace: true });
    }
  }, [requestedInstrumentId, navigate]);

  const buildDirectoryParams = (overrides: {
    tab?: MarketCategoryTab;
    page?: number;
    cap?: MarketCapFilter;
    sort?: MarketDirectorySort;
  }) => {
    const nextTab = overrides.tab ?? activeTab;
    const nextPage = overrides.page ?? currentPage;
    const nextCap = overrides.cap ?? marketCapFilter;
    const nextSort = overrides.sort ?? sortOrder;
    const params: Record<string, string> = { tab: nextTab, page: String(nextPage) };
    if (nextTab === 'stocks' || nextTab === 'crypto') {
      if (nextCap !== 'ALL') params.cap = nextCap;
      if (nextSort !== 'market_cap_desc') params.sort = nextSort;
    }
    return params;
  };

  const handleCategoryChange = (tab: MarketCategoryTab) => {
    setTableFilter('');
    setDebouncedFilter('');
    setSearchParams({ tab, page: '1' }, { replace: true });
  };

  const handlePageChange = (nextPage: number) => {
    setSearchParams(buildDirectoryParams({ page: nextPage }), { replace: true });
  };

  const handleMarketCapFilterChange = (cap: MarketCapFilter) => {
    setSearchParams(buildDirectoryParams({ cap, page: 1 }), { replace: true });
  };

  const handleSortChange = (sort: MarketDirectorySort) => {
    setSearchParams(buildDirectoryParams({ sort, page: 1 }), { replace: true });
  };

  const handleSelectInstrument = (instrumentId: string) => {
    navigate(`/markets/${instrumentId}`);
  };

  const handleSelectFromSearch = (inst: Instrument) => {
    navigate(`/markets/${inst.id}`);
  };

  const activeMovers: TopMoverItem[] = useMemo(() => {
    const movers = overview?.movers;
    if (!movers) return [];
    if (movers['1W']?.length > 0) return movers['1W'];
    return movers['1D']?.length ? movers['1D'] : movers['1M'] ?? [];
  }, [overview?.movers]);

  const counts = directory?.counts ?? overview?.counts ?? {
    EQUITY: overview?.equities?.length ?? 0,
    MUTUAL_FUND: overview?.mutual_funds?.length ?? 0,
    CRYPTO: overview?.cryptocurrencies?.length ?? 0,
    INDEX: overview?.indices?.length ?? 0,
  };

  const rows: MarketOverviewItem[] = directory?.results ?? [];
  const totalItems = directory?.total ?? rows.length;
  const totalPages = directory?.total_pages ?? 1;
  const startIdx = totalItems === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
  const endIdx = Math.min(totalItems, currentPage * PAGE_SIZE);

  const renderMoverChips = (isClone = false) =>
    activeMovers.map((mover) => {
      const change = formatChangePct(mover.change_percent);
      return (
        <button
          key={`${isClone ? 'clone-' : ''}${mover.id}`}
          type="button"
          tabIndex={isClone ? -1 : undefined}
          onClick={() => handleSelectInstrument(mover.id)}
          className={styles.tickerItem}
        >
          <span className={styles.tickerSymbol}>{mover.symbol}</span>
          <span className={styles.tickerPrice}>{formatMarketPrice(mover.price, mover.currency || 'INR')}</span>
          {change && (
            <span className={change.isPositive ? styles.deltaPositive : styles.deltaNegative}>
              {change.text}
            </span>
          )}
        </button>
      );
    });

  const columnTitles =
    activeTab === 'mutual-funds'
      ? { primary: 'Mutual Fund Scheme', midA: 'Fund / Plan', midB: '30D Return', right: 'NAV · 24h' }
      : activeTab === 'crypto'
        ? { primary: 'Cryptocurrency', midA: 'Market Cap · Range', midB: 'Volume · 30D', right: 'Price · 24h' }
        : activeTab === 'indices'
          ? { primary: 'Benchmark Index', midA: 'Day Range', midB: '30D Performance', right: 'Level · Chg' }
          : { primary: 'Stock', midA: 'Market Cap · Sector', midB: 'Volume · 30D', right: 'Price · 24h' };

  const filterPlaceholder =
    activeTab === 'stocks'
      ? 'Filter all stocks by symbol, name, or sector...'
      : activeTab === 'mutual-funds'
        ? 'Filter mutual funds by scheme or code...'
        : activeTab === 'crypto'
          ? 'Filter cryptocurrencies...'
          : 'Filter indices...';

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
          {/* Moving Top Movers Ticker Banner (1W last week top movers) */}
          {activeMovers.length > 0 && (
            <section aria-label="Top Movers Ticker" className={styles.tickerBar}>
              <div className={styles.tickerViewport}>
                <div className={styles.tickerTrack}>
                  {renderMoverChips(false)}
                  <div className={`flex items-center gap-2 ${styles.tickerClone}`} aria-hidden="true">
                    {renderMoverChips(true)}
                  </div>
                </div>
              </div>
            </section>
          )}

          {/* 4-Category Switcher Bar: Stocks | Mutual Funds | Cryptocurrencies | Indices */}
          <nav className={styles.categoryNav} aria-label="Asset categories">
            <button
              type="button"
              onClick={() => handleCategoryChange('stocks')}
              className={`${styles.categoryTab} ${activeTab === 'stocks' ? styles.categoryTabActive : ''}`.trim()}
            >
              <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Stocks</span>
              <span className={styles.categoryCount}>{counts.EQUITY}</span>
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
              <span className={styles.categoryCount}>{counts.MUTUAL_FUND}</span>
            </button>

            <button
              type="button"
              onClick={() => handleCategoryChange('crypto')}
              className={`${styles.categoryTab} ${activeTab === 'crypto' ? styles.categoryTabActive : ''}`.trim()}
            >
              <Coins className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Cryptocurrencies</span>
              <span className={styles.categoryCount}>{counts.CRYPTO}</span>
            </button>

            <button
              type="button"
              onClick={() => handleCategoryChange('indices')}
              className={`${styles.categoryTab} ${activeTab === 'indices' ? styles.categoryTabActive : ''}`.trim()}
            >
              <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Indices</span>
              <span className={styles.categoryCount}>{counts.INDEX}</span>
            </button>
          </nav>

          {/* Directory Filter & Pagination Summary Toolbar */}
          <div className={styles.toolbarRow}>
            <div className={styles.inlineFilterWrap}>
              <Search className={styles.inlineFilterIcon} aria-hidden="true" />
              <input
                type="search"
                value={tableFilter}
                onChange={(e) => {
                  setTableFilter(e.target.value);
                  if (currentPage !== 1) {
                    setSearchParams(buildDirectoryParams({ page: 1 }), { replace: true });
                  }
                }}
                placeholder={filterPlaceholder}
                aria-label={filterPlaceholder}
                className={styles.inlineFilterInput}
              />
            </div>

            {supportsMarketCapControls && (
              <div className={styles.toolbarControls}>
                <select
                  aria-label="Filter by market cap"
                  value={marketCapFilter}
                  onChange={(e) => handleMarketCapFilterChange(e.target.value as MarketCapFilter)}
                  className={styles.filterSelect}
                >
                  <option value="ALL">All Market Caps</option>
                  <option value="LARGE_CAP">Large Cap</option>
                  <option value="MID_CAP">Mid Cap</option>
                  <option value="SMALL_CAP">Small Cap</option>
                  <option value="MICRO_CAP">Micro Cap</option>
                </select>

                <select
                  aria-label="Sort instruments"
                  value={sortOrder}
                  onChange={(e) => handleSortChange(e.target.value as MarketDirectorySort)}
                  className={styles.filterSelect}
                >
                  <option value="market_cap_desc">Market Cap: High → Low</option>
                  <option value="market_cap_asc">Market Cap: Low → High</option>
                  <option value="symbol_asc">Symbol: A → Z</option>
                </select>
              </div>
            )}

            <div className={styles.countMeta}>
              {totalItems > 0 ? `Showing ${startIdx}–${endIdx} of ${totalItems}` : '0 results'}
            </div>
          </div>

          {isDirectoryError && (
            <div className="p-3 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-400 flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>
                  Failed to load market directory:{' '}
                  {directoryError instanceof Error ? directoryError.message : 'Network error'}
                </span>
              </div>
              <button
                type="button"
                onClick={() => refetchDirectory()}
                className="underline hover:text-rose-300 font-semibold"
              >
                Retry
              </button>
            </div>
          )}

          {/* Paginated Multi-Column Directory */}
          <section className={styles.listCard} aria-label={columnTitles.primary}>
            {isLoadingDirectory && rows.length === 0 ? (
              <div className="p-8 text-center text-xs text-[var(--color-text-muted)] animate-pulse">
                Loading {columnTitles.primary.toLowerCase()} directory...
              </div>
            ) : rows.length > 0 ? (
              <div className="overflow-x-auto w-full">
              <table className={styles.marketTable}>
                <thead>
                  <tr>
                    <th>{columnTitles.primary}</th>
                    <th className={styles.colDesktopOnly}>{columnTitles.midA}</th>
                    <th className={styles.colDesktopOnly}>{columnTitles.midB}</th>
                    <th className={styles.thRight}>{columnTitles.right}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((item) => {
                    const change24h = formatChangePct(item.change_percent);
                    const change30d = formatChangePct(item.change_30d_percent);
                    const exchangeLabel =
                      item.exchange ||
                      (activeTab === 'mutual-funds'
                        ? 'AMFI'
                        : activeTab === 'crypto'
                          ? 'CRYPTO'
                          : '');

                    const hasRange = item.low_price != null && item.high_price != null;
                    const dayRangeLabel = hasRange
                      ? `${formatMarketPrice(item.low_price, 'INR')} – ${formatMarketPrice(item.high_price, 'INR')}`
                      : null;

                    const mcapFormatted = formatCompactMetric(item.market_cap, true);
                    const capTierLabel = formatMarketCapTier(item.market_cap_category);
                    const dayVolFormatted = formatCompactMetric(
                      item.volume ?? item.volume_24h,
                      activeTab === 'crypto'
                    );
                    const monthVolFormatted = formatCompactMetric(item.monthly_volume, false);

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
                        {/* Col 1: Primary Symbol, Exchange & Name */}
                        <td className={styles.tableCell}>
                          <div className={styles.rowTitleLine}>
                            <span className={styles.rowSymbol}>{item.symbol}</span>
                            {exchangeLabel && <span className={styles.rowExchange}>{exchangeLabel}</span>}
                          </div>
                          <div className={styles.rowName}>{item.name}</div>
                          {(item.plan_type || item.option_type || mcapFormatted || capTierLabel || dayVolFormatted) && (
                            <div className={styles.mobileOnlyTags}>
                              {item.plan_type && <span className={styles.rowTag}>{item.plan_type}</span>}
                              {item.option_type && <span className={styles.rowTag}>{item.option_type}</span>}
                              {mcapFormatted && <span className={styles.rowTag}>MCap: {mcapFormatted}</span>}
                              {capTierLabel && <span className={styles.rowTag}>{capTierLabel}</span>}
                              {dayVolFormatted && <span className={styles.rowTag}>Vol: {dayVolFormatted}</span>}
                            </div>
                          )}
                        </td>

                        {/* Col 2 (Desktop): Market Cap / Sector / Fund / Day Range */}
                        <td className={`${styles.tableCell} ${styles.colDesktopOnly}`.trim()}>
                          {activeTab === 'crypto' ? (
                            <div className={styles.metricStack}>
                              <span className={styles.metricPrimary}>{mcapFormatted || capTierLabel || '—'}</span>
                              {dayRangeLabel ? (
                                <span className={styles.metricSub}>{dayRangeLabel}</span>
                              ) : (
                                capTierLabel && mcapFormatted && <span className={styles.metricSub}>{capTierLabel}</span>
                              )}
                            </div>
                          ) : activeTab === 'mutual-funds' ? (
                            <div className={styles.metricStack}>
                              <span className={styles.metricPrimary}>{item.fund_house || 'AMFI Scheme'}</span>
                              {(item.plan_type || item.option_type) && (
                                <div className={styles.rowTags}>
                                  {item.plan_type && <span className={styles.rowTag}>{item.plan_type}</span>}
                                  {item.option_type && <span className={styles.rowTag}>{item.option_type}</span>}
                                </div>
                              )}
                            </div>
                          ) : (
                            <div className={styles.metricStack}>
                              <span className={styles.metricPrimary}>
                                {mcapFormatted || item.sector || dayRangeLabel || '—'}
                              </span>
                              <div className={styles.metricSubRow}>
                                {capTierLabel && <span className={styles.rowTag}>{capTierLabel}</span>}
                                {mcapFormatted && item.sector ? (
                                  <span className={styles.metricSub}>{item.sector}</span>
                                ) : (
                                  dayRangeLabel && <span className={styles.metricSub}>{dayRangeLabel}</span>
                                )}
                              </div>
                            </div>
                          )}
                        </td>

                        {/* Col 3 (Desktop): Volume (Day / Monthly) & 30D Change */}
                        <td className={`${styles.tableCell} ${styles.colDesktopOnly}`.trim()}>
                          {activeTab === 'mutual-funds' ? (
                            <div className={styles.metricStack}>
                              {change30d ? (
                                <span className={change30d.isPositive ? styles.deltaPositive : styles.deltaNegative}>
                                  30D: {change30d.text}
                                </span>
                              ) : (
                                <span className={styles.deltaMuted}>30D: —</span>
                              )}
                              {item.isin && <span className={styles.metricSub}>{item.isin}</span>}
                            </div>
                          ) : (
                            <div className={styles.metricStack}>
                              <span className={styles.metricPrimary}>
                                {dayVolFormatted ? `Vol: ${dayVolFormatted}` : monthVolFormatted ? `30D Vol: ${monthVolFormatted}` : 'Vol: —'}
                              </span>
                              <div className={styles.metricSubRow}>
                                {change30d && (
                                  <span className={change30d.isPositive ? styles.deltaPositive : styles.deltaNegative}>
                                    30D: {change30d.text}
                                  </span>
                                )}
                                {dayVolFormatted && monthVolFormatted && activeTab === 'stocks' && (
                                  <span className={styles.metricSub}>30D Vol: {monthVolFormatted}</span>
                                )}
                              </div>
                            </div>
                          )}
                        </td>

                        {/* Col 4: Price & 24h Change */}
                        <td className={styles.tableCellRight}>
                          <div className={styles.rightCluster}>
                            <div className={styles.priceChgWrap}>
                              <span className={styles.rowPrice}>{formatMarketPrice(item.price, 'INR')}</span>
                              {change24h ? (
                                <span className={change24h.isPositive ? styles.deltaPositive : styles.deltaNegative}>
                                  {change24h.text}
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
              </div>
            ) : (
              <div className="p-8 text-xs text-[var(--color-text-muted)] text-center">
                No instruments match your filter.
              </div>
            )}

            {/* Pagination Footer */}
            {totalPages > 1 && (
              <div className={styles.paginationBar} aria-label="Directory pagination">
                <button
                  type="button"
                  disabled={!directory?.has_previous || isFetchingDirectory}
                  onClick={() => handlePageChange(Math.max(1, currentPage - 1))}
                  className={styles.pageBtn}
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </button>

                <span className={styles.pageStatus}>
                  Page {currentPage} of {totalPages}
                </span>

                <button
                  type="button"
                  disabled={!directory?.has_next || isFetchingDirectory}
                  onClick={() => handlePageChange(Math.min(totalPages, currentPage + 1))}
                  className={styles.pageBtn}
                >
                  <span>Next</span>
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
};
