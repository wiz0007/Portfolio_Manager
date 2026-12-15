import React, { useState } from 'react';
import { usePortfolios } from '@/features/portfolios/hooks/usePortfolios';
import {
  useBenchmarks,
  useBenchmarkComparison,
  usePortfolioAllocation,
  usePortfolioPerformance,
} from '../api/analyticsApi';
import { HistoricalPerformanceChart } from '../components/HistoricalPerformanceChart';
import { BenchmarkComparisonChart } from '../components/BenchmarkComparisonChart';
import { AllocationBreakdownCard } from '../components/AllocationBreakdownCard';
import { Card } from '@/shared/ui/Card';
import { Loader2, BarChart3, Sparkles } from 'lucide-react';
import { AiAssistantModal } from '@/features/ai-insights';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';

export const AnalyticsPage: React.FC = () => {
  const { data: portfolios, isLoading: isPortfoliosLoading } = usePortfolios();
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string>('');
  const [selectedRange, setSelectedRange] = useState<string>('1Y');
  const [selectedBenchmarkId, setSelectedBenchmarkId] = useState<string>('');
  const [allocationAsOfDate, setAllocationAsOfDate] = useState<string>('');
  const [isAiModalOpen, setIsAiModalOpen] = useState<boolean>(false);

  // Auto-select first portfolio
  const activePortfolioId = selectedPortfolioId || (portfolios && portfolios.length > 0 ? portfolios[0].id : '');

  // Compute start_date dynamically from selectedRange
  const { startDate, endDate } = React.useMemo(() => {
    const end = new Date();
    const start = new Date();
    switch (selectedRange) {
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
      case '3Y':
        start.setFullYear(start.getFullYear() - 3);
        break;
      case '5Y':
        start.setFullYear(start.getFullYear() - 5);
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

  const { data: performance, isLoading: isPerfLoading } = usePortfolioPerformance(activePortfolioId, startDate, endDate);
  const { data: allocation } = usePortfolioAllocation(activePortfolioId, allocationAsOfDate || undefined);
  const { data: benchmarks } = useBenchmarks();

  const activeBenchmarkId = selectedBenchmarkId || (benchmarks && benchmarks.length > 0 ? benchmarks[0].id : '');
  const { data: comparison } = useBenchmarkComparison(activePortfolioId, activeBenchmarkId, startDate, endDate);

  const ranges = ['1M', '3M', '6M', '1Y', '3Y', '5Y', 'ALL'];

  if (isPortfoliosLoading) {
    return (
      <div className="py-24 flex flex-col items-center justify-center text-theme-text-muted">
        <Loader2 className="h-8 w-8 animate-spin text-theme-primary mb-2" />
        <p className="text-sm">Loading analytics intelligence...</p>
      </div>
    );
  }

  if (!portfolios || portfolios.length === 0) {
    return (
      <Card className="p-8 text-center border-theme-border bg-theme-surface">
        <div className="h-12 w-12 rounded-2xl bg-theme-primary-subtle border border-theme-primary/30 text-theme-primary flex items-center justify-center mx-auto mb-4">
          <BarChart3 className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-theme-text">No Portfolios Found</h2>
        <p className="text-xs text-theme-text-muted mt-1">
          Create a portfolio and record investments to unlock performance analytics, allocation breakdowns, and benchmark comparisons.
        </p>
      </Card>
    );
  }

  const currency = performance?.currency || 'INR';

  return (
    <div className="space-y-4 min-w-0">
      {/* Slim Command Bar (navbar already renders "Analytics & Insights") */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--color-border-subtle)]">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activePortfolioId}
            onChange={(e) => setSelectedPortfolioId(e.target.value)}
            aria-label="Select portfolio"
            className="text-xs rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] text-[var(--color-text-primary)] px-2.5 py-1.5 font-medium"
          >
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
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-[var(--color-brand-primary-subtle)] text-[var(--color-brand-primary)] hover:bg-[var(--color-surface-hover)] transition-colors shrink-0"
          title="Ask AI to explain your performance and allocation"
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          <span>AI Insights</span>
        </button>
      </div>

      <AiAssistantModal
        isOpen={isAiModalOpen}
        onClose={() => setIsAiModalOpen(false)}
        portfolioId={activePortfolioId}
        portfolioName={portfolios.find((p) => p.id === activePortfolioId)?.name}
        as_of_date={endDate}
      />

      {/* Unified Content-Fitted KPI Strip */}
      {performance && (
        <div className={sectionStyles.kpiStrip}>
          <div className={`${sectionStyles.kpiSegment} ${sectionStyles.kpiSegmentPrimary}`}>
            <span className={sectionStyles.kpiLabel}>Current Market Value</span>
            <div className={sectionStyles.kpiValueRow}>
              <span className={sectionStyles.kpiCurrency}>{currency}</span>
              <span className={sectionStyles.kpiValuePrimary}>
                {parseFloat(performance.current_value).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
            <span className={sectionStyles.kpiFooter}>
              Invested: {currency}{' '}
              {parseFloat(performance.current_cost_basis).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>

          <div className={sectionStyles.kpiSegment}>
            <span className={sectionStyles.kpiLabel}>Total Profit / Loss</span>
            <div className={sectionStyles.kpiValueRow}>
              <span className={sectionStyles.kpiCurrency}>{currency}</span>
              <span
                className={`${sectionStyles.kpiValue} ${
                  parseFloat(performance.total_pnl) >= 0
                    ? sectionStyles.kpiValuePositive
                    : sectionStyles.kpiValueNegative
                }`.trim()}
              >
                {parseFloat(performance.total_pnl) >= 0 ? '+' : ''}
                {parseFloat(performance.total_pnl).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
            <span className={sectionStyles.kpiFooter}>
              Realized: {currency}{' '}
              {parseFloat(performance.realized_pnl).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>

          <div className={sectionStyles.kpiSegment}>
            <span className={sectionStyles.kpiLabel}>Absolute Return</span>
            <div className={sectionStyles.kpiValueRow}>
              <span className={sectionStyles.kpiValue}>
                {performance.absolute_return_pct ? `${parseFloat(performance.absolute_return_pct).toFixed(2)}%` : '—'}
              </span>
            </div>
            <span className={sectionStyles.kpiFooter}>Cumulative growth</span>
          </div>

          <div className={sectionStyles.kpiSegment}>
            <span className={sectionStyles.kpiLabel}>XIRR</span>
            <div className={sectionStyles.kpiValueRow}>
              <span className={sectionStyles.kpiValue} style={{ color: 'var(--color-brand-primary)' }}>
                {performance.xirr_pct ? `${parseFloat(performance.xirr_pct).toFixed(2)}%` : '—'}
              </span>
            </div>
            <span className={sectionStyles.kpiFooter}>{performance.xirr_status}</span>
          </div>
        </div>
      )}

      {/* Historical Growth Chart */}
      {isPerfLoading ? (
        <div className="py-12 flex justify-center text-[var(--color-text-muted)]">
          <Loader2 className="h-6 w-6 animate-spin text-[var(--color-brand-primary)]" />
        </div>
      ) : performance ? (
        <HistoricalPerformanceChart points={performance.history} currency={currency} />
      ) : null}

      {/* Grid: Allocation and Benchmark Comparison */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
        {allocation && (
          <AllocationBreakdownCard
            categories={allocation.by_asset_category}
            currency={currency}
            totalMarketValue={allocation.total_market_value}
            asOfDate={allocationAsOfDate}
            onAsOfDateChange={setAllocationAsOfDate}
          />
        )}

        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-theme-text">Benchmark Relative Performance</h3>
            {benchmarks && benchmarks.length > 0 && (
              <select
                value={activeBenchmarkId}
                onChange={(e) => setSelectedBenchmarkId(e.target.value)}
                className="text-xs rounded-xl border border-theme-border bg-theme-surface text-theme-text px-2.5 py-1.5"
              >
                {benchmarks.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.symbol})
                  </option>
                ))}
              </select>
            )}
          </div>

          {comparison ? (
            <BenchmarkComparisonChart
              points={comparison.points}
              benchmarkSymbol={comparison.benchmark_symbol}
              targetName={performance?.portfolio_name || 'Portfolio'}
              excessReturnPct={comparison.excess_return_pct}
            />
          ) : (
            <div className="p-8 text-center text-xs text-theme-text-muted border border-theme-border rounded-xl bg-theme-surface">
              Select an index benchmark above to inspect normalized Excess Return and relative returns.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
