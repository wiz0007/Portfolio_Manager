import React, { useMemo, useState } from 'react';
import { BarChart3, Briefcase, Loader2, Sparkles, TrendingUp } from 'lucide-react';
import { usePortfolios } from '@/features/portfolios/hooks/usePortfolios';
import { AiAssistantModal } from '@/features/ai-insights';
import {
  useBenchmarks,
  useBenchmarkComparison,
  useOverviewAllocation,
  usePortfolioAllocation,
  usePortfolioPerformance,
  useUserAnalyticsOverview,
} from '../api/analyticsApi';
import { HistoricalPerformanceChart } from '../components/HistoricalPerformanceChart';
import { BenchmarkComparisonChart } from '../components/BenchmarkComparisonChart';
import { AllocationBreakdownCard } from '../components/AllocationBreakdownCard';
import { PeriodGrowthMetric } from '../types';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from './AnalyticsPage.module.css';

const formatCurrencyVal = (val: string | number | null | undefined, currency = 'INR', withSign = false): string => {
  if (val === null || val === undefined || val === '') return '—';
  const num = typeof val === 'number' ? val : parseFloat(val);
  if (!Number.isFinite(num)) return '—';
  const abs = Math.abs(num);
  const formatted = abs.toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const prefix = num < 0 ? '-' : withSign && num > 0 ? '+' : '';
  return `${prefix}${currency} ${formatted}`;
};

const formatCompactAmount = (val: string | null | undefined, currency = 'INR'): string => {
  if (!val) return '—';
  const num = parseFloat(val);
  if (!Number.isFinite(num)) return '—';
  const sign = num > 0 ? '+' : num < 0 ? '-' : '';
  const abs = Math.abs(num);
  const sym = currency === 'INR' ? '₹' : `${currency} `;
  if (currency === 'INR') {
    if (abs >= 1e7) return `${sign}${sym}${(abs / 1e7).toFixed(2)}Cr`;
    if (abs >= 1e5) return `${sign}${sym}${(abs / 1e5).toFixed(2)}L`;
  }
  return `${sign}${sym}${abs.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
};

const formatPct = (val: string | null | undefined): string => {
  if (val === null || val === undefined || val === '') return '—';
  const num = parseFloat(val);
  if (!Number.isFinite(num)) return '—';
  return `${num > 0 ? '+' : ''}${num.toFixed(2)}%`;
};

const formatStartDate = (isoDate: string | null | undefined): string => {
  if (!isoDate) return 'Not started';
  try {
    return new Date(`${isoDate}T00:00:00`).toLocaleDateString('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return isoDate;
  }
};

const formatTenure = (isoDate: string | null | undefined): string => {
  if (!isoDate) return 'No recorded investments';
  const start = new Date(`${isoDate}T00:00:00`).getTime();
  const now = Date.now();
  if (!Number.isFinite(start) || start > now) return 'Just started';
  const totalDays = Math.max(1, Math.floor((now - start) / (1000 * 60 * 60 * 24)));
  if (totalDays < 30) return `${totalDays} ${totalDays === 1 ? 'day' : 'days'} active`;
  const months = Math.floor(totalDays / 30);
  if (months < 12) return `${months} ${months === 1 ? 'mo' : 'mos'} active`;
  const years = Math.floor(months / 12);
  const remMonths = months % 12;
  return remMonths > 0 ? `${years}y ${remMonths}m active` : `${years}y active`;
};

const getGrowthToneClass = (val: string | null | undefined): string => {
  if (!val) return styles.textNeutral;
  const num = parseFloat(val);
  if (!Number.isFinite(num) || num === 0) return styles.textNeutral;
  return num > 0 ? styles.textPositive : styles.textNegative;
};

export const AnalyticsPage: React.FC = () => {
  const { data: portfolios, isLoading: isPortfoliosLoading } = usePortfolios();
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string>('');
  const [selectedRange, setSelectedRange] = useState<string>('1Y');
  const [selectedBenchmarkId, setSelectedBenchmarkId] = useState<string>('');
  const [allocationAsOfDate, setAllocationAsOfDate] = useState<string>('');
  const [isAiModalOpen, setIsAiModalOpen] = useState<boolean>(false);

  const isAllPortfolios = selectedPortfolioId === '';
  const benchmarkPortfolioId = selectedPortfolioId || (portfolios && portfolios.length > 0 ? portfolios[0].id : '');

  const { startDate, endDate } = useMemo(() => {
    const end = new Date();
    const start = new Date();
    switch (selectedRange) {
      case '1W':
        start.setDate(start.getDate() - 7);
        break;
      case '1M':
        start.setMonth(start.getMonth() - 1);
        break;
      case '3M':
        start.setMonth(start.getMonth() - 3);
        break;
      case '6M':
        start.setMonth(start.getMonth() - 6);
        break;
      case '1Y':
        start.setFullYear(start.getFullYear() - 1);
        break;
      case 'ALL':
      default:
        return { startDate: undefined, endDate: undefined };
    }
    return {
      startDate: start.toISOString().split('T')[0],
      endDate: end.toISOString().split('T')[0],
    };
  }, [selectedRange]);

  const { data: userOverview, isLoading: isOverviewLoading } = useUserAnalyticsOverview(
    startDate,
    endDate,
    Boolean(portfolios && portfolios.length > 0)
  );
  const { data: singlePerf, isLoading: isSinglePerfLoading } = usePortfolioPerformance(
    selectedPortfolioId,
    startDate,
    endDate,
    !isAllPortfolios
  );

  const { data: overviewAllocation } = useOverviewAllocation(
    allocationAsOfDate || undefined,
    isAllPortfolios && Boolean(portfolios && portfolios.length > 0)
  );
  const { data: singleAllocation } = usePortfolioAllocation(
    selectedPortfolioId,
    allocationAsOfDate || undefined,
    !isAllPortfolios
  );

  const { data: benchmarks } = useBenchmarks();

  const defaultBenchmarkId = useMemo(() => {
    if (!benchmarks || benchmarks.length === 0) return '';
    const nifty = benchmarks.find(
      (b) => b.symbol.toUpperCase() === 'NIFTY50' || b.symbol.toUpperCase() === 'NIFTY 50'
    );
    return nifty ? nifty.id : benchmarks[0].id;
  }, [benchmarks]);

  const activeBenchmarkId = selectedBenchmarkId || defaultBenchmarkId;
  const { data: comparison } = useBenchmarkComparison(
    benchmarkPortfolioId,
    activeBenchmarkId,
    startDate,
    endDate
  );

  const ranges = ['1W', '1M', '3M', '6M', '1Y', 'ALL'];

  if (isPortfoliosLoading) {
    return (
      <div className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
        <Loader2 className="h-6 w-6 animate-spin text-[var(--color-brand-primary)]" aria-hidden="true" />
        <p className={sectionStyles.stateDesc}>Loading portfolio analytics...</p>
      </div>
    );
  }

  if (!portfolios || portfolios.length === 0) {
    return (
      <div className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
        <BarChart3 className="h-7 w-7 text-[var(--color-brand-primary)]" aria-hidden="true" />
        <h2 className={sectionStyles.stateTitle}>No Portfolios Found</h2>
        <p className={sectionStyles.stateDesc}>
          Create a portfolio and record investments to track weekly, monthly, annual, and overall growth.
        </p>
      </div>
    );
  }

  const activeSummary = isAllPortfolios ? userOverview : singlePerf;
  const activeAllocation = isAllPortfolios ? overviewAllocation : singleAllocation;
  const isPerfLoading = isAllPortfolios ? isOverviewLoading : isSinglePerfLoading;
  const currency = activeSummary?.currency || 'INR';

  const renderPeriodMetric = (label: string, metric: PeriodGrowthMetric | null | undefined) => {
    const pctStr = formatPct(metric?.pct);
    const amtStr = formatCompactAmount(metric?.amount, currency);
    const displayLabel = metric?.is_partial_period ? `${label}*` : label;

    return (
      <div className={styles.growthCell}>
        <span className={styles.growthPeriodLabel}>{displayLabel}</span>
        <span className={`${styles.growthPctValue} ${getGrowthToneClass(metric?.pct)}`}>{pctStr}</span>
        <span className={styles.growthSubAmount}>{amtStr}</span>
      </div>
    );
  };

  const overallAmount = activeSummary?.overall_growth?.amount ?? activeSummary?.total_pnl;
  const overallPct = activeSummary?.overall_growth?.pct ?? activeSummary?.absolute_return_pct;
  const benchmarkPortfolioName =
    portfolios.find((p) => p.id === benchmarkPortfolioId)?.name || 'Portfolio';

  return (
    <div className={styles.page}>
      {/* Slim Command Bar */}
      <div className={styles.commandBar}>
        <div className={styles.commandLeft}>
          <select
            value={selectedPortfolioId}
            onChange={(e) => setSelectedPortfolioId(e.target.value)}
            aria-label="Select portfolio"
            className={styles.selectInput}
          >
            <option value="">All Portfolios ({portfolios.length})</option>
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.base_currency})
              </option>
            ))}
          </select>

          <div className={sectionStyles.segmentedGroup} role="group" aria-label="Time range">
            {ranges.map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setSelectedRange(r)}
                className={`${sectionStyles.segmentedBtn} ${
                  selectedRange === r ? sectionStyles.segmentedBtnActive : ''
                }`.trim()}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <button
          type="button"
          onClick={() => setIsAiModalOpen(true)}
          className={styles.aiBtn}
          title="Ask AI to explain your performance and allocation"
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          <span>AI Insights</span>
        </button>
      </div>

      <AiAssistantModal
        isOpen={isAiModalOpen}
        onClose={() => setIsAiModalOpen(false)}
        portfolioId={benchmarkPortfolioId}
        portfolioName={benchmarkPortfolioName}
        as_of_date={endDate}
      />

      {/* Primary Focus: Content-Fitted KPI Strip (Overall Growth, Start Date, Weekly / Monthly / Annual Growth) */}
      {activeSummary && (
        <div className={sectionStyles.kpiStrip}>
          {/* Primary Segment: Current Value & Overall Growth */}
          <div className={`${sectionStyles.kpiSegment} ${sectionStyles.kpiSegmentPrimary}`}>
            <span className={sectionStyles.kpiLabel}>
              {isAllPortfolios ? 'Combined Portfolio Value' : 'Portfolio Value'}
            </span>
            <div className={sectionStyles.kpiValueRow}>
              <span className={sectionStyles.kpiCurrency}>{currency}</span>
              <span className={sectionStyles.kpiValuePrimary}>
                {parseFloat(activeSummary.current_value).toLocaleString('en-IN', {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </span>
            </div>
            <div className={sectionStyles.kpiFooter}>
              <span>Invested: {formatCurrencyVal(activeSummary.current_cost_basis, currency)}</span>
              <span className={getGrowthToneClass(overallPct)}>
                Overall {formatCompactAmount(overallAmount, currency)} ({formatPct(overallPct)})
              </span>
            </div>
          </div>

          {/* Secondary Segment 1: Started Investing & Holdings Scope */}
          <div className={sectionStyles.kpiSegment}>
            <span className={sectionStyles.kpiLabel}>Started Investing</span>
            <div className={sectionStyles.kpiValueRow}>
              <span className={sectionStyles.kpiValue}>
                {formatStartDate(activeSummary.started_investing_at)}
              </span>
            </div>
            <div className={sectionStyles.kpiFooter}>
              <span>{formatTenure(activeSummary.started_investing_at)}</span>
              <span>
                {activeSummary.active_holdings_count} active{' '}
                {activeSummary.active_holdings_count === 1 ? 'asset' : 'assets'}
              </span>
            </div>
          </div>

          {/* Secondary Segment 2: Weekly / Monthly / Annual Growth */}
          <div className={sectionStyles.kpiSegment}>
            <div className={styles.growthGrid}>
              {renderPeriodMetric('Weekly', activeSummary.weekly_growth)}
              {renderPeriodMetric('Monthly', activeSummary.monthly_growth)}
              {renderPeriodMetric('Annual', activeSummary.annual_growth)}
            </div>
            <div className={sectionStyles.kpiFooter}>
              <span>
                XIRR:{' '}
                <strong className={getGrowthToneClass(activeSummary.xirr_pct)}>
                  {formatPct(activeSummary.xirr_pct)}
                </strong>
              </span>
              {(activeSummary.weekly_growth?.is_partial_period ||
                activeSummary.monthly_growth?.is_partial_period ||
                activeSummary.annual_growth?.is_partial_period) && <span>*Since start</span>}
            </div>
          </div>
        </div>
      )}

      {/* Secondary Focus 1: Historical Growth Curve */}
      {isPerfLoading && !activeSummary ? (
        <div className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
          <Loader2 className="h-5 w-5 animate-spin text-[var(--color-brand-primary)]" aria-hidden="true" />
          <span className={sectionStyles.stateDesc}>Calculating historical performance...</span>
        </div>
      ) : activeSummary ? (
        <HistoricalPerformanceChart
          points={activeSummary.history}
          currency={currency}
          title={
            isAllPortfolios
              ? 'All Portfolios Growth History'
              : `${singlePerf?.portfolio_name || 'Portfolio'} Growth History`
          }
        />
      ) : null}

      {/* Secondary Focus 2: Your Portfolios Performance Breakdown */}
      {userOverview && userOverview.portfolios.length > 0 && (
        <section className={sectionStyles.panel} aria-label="Portfolios Performance Breakdown">
          <div className={sectionStyles.panelHeader}>
            <div className={sectionStyles.panelHeadingGroup}>
              <h2 className={sectionStyles.panelTitle}>
                <Briefcase className={sectionStyles.panelTitleIcon} aria-hidden="true" />
                <span>Portfolios Performance</span>
                <span className={sectionStyles.headerCountMeta}>
                  ({userOverview.portfolios.length})
                </span>
              </h2>
            </div>
            {!isAllPortfolios && (
              <button
                type="button"
                onClick={() => setSelectedPortfolioId('')}
                className={sectionStyles.headerLink}
              >
                Show All Portfolios
              </button>
            )}
          </div>

          <div className={styles.tableScroll}>
            <table className={styles.portfolioTable}>
              <thead>
                <tr>
                  <th>Portfolio</th>
                  <th>Started</th>
                  <th className={styles.thRight}>Value</th>
                  <th className={styles.thRight}>Weekly</th>
                  <th className={styles.thRight}>Monthly</th>
                  <th className={styles.thRight}>Annual</th>
                  <th className={styles.thRight}>Overall</th>
                </tr>
              </thead>
              <tbody>
                {userOverview.portfolios.map((row) => {
                  const isSelected = selectedPortfolioId === row.portfolio_id;
                  return (
                    <tr
                      key={row.portfolio_id}
                      tabIndex={0}
                      onClick={() =>
                        setSelectedPortfolioId((prev) =>
                          prev === row.portfolio_id ? '' : row.portfolio_id
                        )
                      }
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          setSelectedPortfolioId((prev) =>
                            prev === row.portfolio_id ? '' : row.portfolio_id
                          );
                        }
                      }}
                      className={`${styles.portfolioRow} ${
                        isSelected ? styles.portfolioRowActive : ''
                      }`.trim()}
                    >
                      <td>
                        <div className={styles.portfolioNameText}>{row.portfolio_name}</div>
                        <div className={styles.portfolioMetaSub}>
                          {row.active_holdings_count} active · Invested{' '}
                          {formatCurrencyVal(row.invested_capital, row.currency)}
                        </div>
                      </td>
                      <td>{formatStartDate(row.started_investing_at)}</td>
                      <td className={styles.tdRight}>
                        {formatCurrencyVal(row.current_value, row.currency)}
                      </td>
                      <td className={`${styles.tdRight} ${getGrowthToneClass(row.weekly_growth_pct)}`}>
                        <div>{formatPct(row.weekly_growth_pct)}</div>
                        <div className={styles.portfolioMetaSub}>
                          {formatCompactAmount(row.weekly_growth_amount, row.currency)}
                        </div>
                      </td>
                      <td className={`${styles.tdRight} ${getGrowthToneClass(row.monthly_growth_pct)}`}>
                        {formatPct(row.monthly_growth_pct)}
                      </td>
                      <td className={`${styles.tdRight} ${getGrowthToneClass(row.annual_growth_pct)}`}>
                        {formatPct(row.annual_growth_pct)}
                      </td>
                      <td className={`${styles.tdRight} ${getGrowthToneClass(row.overall_growth_pct)}`}>
                        <div>{formatPct(row.overall_growth_pct)}</div>
                        <div className={styles.portfolioMetaSub}>
                          {formatCompactAmount(row.total_pnl, row.currency)}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Tertiary Band: Allocation & % Return Benchmark Comparison */}
      <div className={styles.lowerGrid}>
        {activeAllocation && (
          <AllocationBreakdownCard
            categories={activeAllocation.by_asset_category}
            currency={activeAllocation.currency || currency}
            totalMarketValue={activeAllocation.total_market_value}
            asOfDate={allocationAsOfDate}
            onAsOfDateChange={setAllocationAsOfDate}
          />
        )}

        <section className={sectionStyles.panel} aria-label="Benchmark Return Comparison">
          <div className={sectionStyles.panelHeader}>
            <div className={sectionStyles.panelHeadingGroup}>
              <h2 className={sectionStyles.panelTitle}>
                <TrendingUp className={sectionStyles.panelTitleIcon} aria-hidden="true" />
                <span>Index Comparison</span>
                {isAllPortfolios && (
                  <span className={sectionStyles.headerCountMeta}>({benchmarkPortfolioName})</span>
                )}
              </h2>
            </div>

            {benchmarks && benchmarks.length > 0 && (
              <select
                value={activeBenchmarkId}
                onChange={(e) => setSelectedBenchmarkId(e.target.value)}
                aria-label="Select benchmark index"
                className={styles.selectInput}
              >
                {benchmarks.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.symbol})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="mt-3">
            {comparison ? (
              <BenchmarkComparisonChart
                points={comparison.points}
                benchmarkSymbol={comparison.benchmark_symbol}
                targetName={benchmarkPortfolioName}
                excessReturnPct={comparison.excess_return_pct}
              />
            ) : (
              <div className={sectionStyles.stateCompact}>
                <div className={sectionStyles.stateDesc}>
                  Select a market index above to compare percentage returns over the selected period.
                </div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};
