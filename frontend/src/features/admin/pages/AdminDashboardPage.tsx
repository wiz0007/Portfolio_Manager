import React, { useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Briefcase,
  Database,
  Layers,
  ShieldCheck,
  TrendingUp,
  Users,
} from 'lucide-react';
import { ErrorState, LoadingState } from '@/design-system';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import {
  useAdminDashboardAllocation,
  useAdminDashboardGrowth,
  useAdminDashboardMarketData,
  useAdminDashboardOverview,
} from '../hooks/useAdminDashboard';
import { AdminDemoMode, AdminGrowthSeriesPoint } from '../types/adminDashboard';
import { formatExactTimestamp } from '../utils/formatActivity';
import { formatIntlCurrency } from '@/shared/utils/formatters';

const SUPPORTED_CURRENCIES = ['INR', 'USD', 'EUR', 'GBP'] as const;

const DEMO_MODE_LABELS: Record<AdminDemoMode, string> = {
  GENUINE_ONLY: 'Genuine Users Only (Default)',
  DEMO_ONLY: 'Seeded Demo Dataset Only',
  COMBINED: 'Combined (Genuine + Demo)',
};

const formatCurrencyDisplay = formatIntlCurrency;

interface GrowthChartProps {
  series: AdminGrowthSeriesPoint[];
  currency: string;
}

const ValuationGrowthChart: React.FC<GrowthChartProps> = React.memo(({ series, currency }) => {
  const chartModel = useMemo(() => {
    if (series.length === 0) return null;
    const width = 640;
    const height = 200;
    const padX = 24;
    const padY = 20;
    const values = series.map((pt) => Number(pt.total_aum) || 0);
    const minVal = Math.min(...values);
    const maxVal = Math.max(...values);
    const span = maxVal - minVal || Math.max(maxVal * 0.1, 1);

    const coords = series.map((pt, idx) => {
      const val = Number(pt.total_aum) || 0;
      const x =
        series.length === 1
          ? width / 2
          : padX + (idx / (series.length - 1)) * (width - padX * 2);
      const y = height - padY - ((val - minVal) / span) * (height - padY * 2);
      return { x, y, point: pt, val };
    });

    const polyline = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' ');
    const areaPath =
      coords.length > 1
        ? `M ${coords[0].x.toFixed(1)} ${(height - padY).toFixed(1)} ` +
          coords.map((c) => `L ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ') +
          ` L ${coords[coords.length - 1].x.toFixed(1)} ${(height - padY).toFixed(1)} Z`
        : '';

    return { width, height, minVal, maxVal, coords, polyline, areaPath };
  }, [series]);

  if (!chartModel) {
    return (
      <p className="text-xs text-theme-text-muted py-6 text-center">
        No recorded historical valuation snapshots matched the selected date range.
      </p>
    );
  }

  const first = series[0];
  const last = series[series.length - 1];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-theme-text-muted">
        <span>
          Range High: <strong className="text-theme-text">{formatCurrencyDisplay(String(chartModel.maxVal), currency)}</strong>
        </span>
        <span>
          Range Low: <strong className="text-theme-text">{formatCurrencyDisplay(String(chartModel.minVal), currency)}</strong>
        </span>
        <span>
          Latest ({last.date}): <strong className="text-theme-text">{formatCurrencyDisplay(last.total_aum, currency)}</strong>
        </span>
      </div>

      <svg
        viewBox={`0 0 ${chartModel.width} ${chartModel.height}`}
        className="w-full h-48 rounded-lg bg-theme-surface/40 border border-theme-border"
        role="img"
        aria-label="Historical Valuation Growth Chart"
      >
        {chartModel.areaPath ? (
          <path d={chartModel.areaPath} fill="currentColor" className="text-theme-primary/15" />
        ) : null}
        {chartModel.coords.length > 1 ? (
          <polyline
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            className="text-theme-primary"
            points={chartModel.polyline}
          />
        ) : null}
        {chartModel.coords.length <= 60 && chartModel.coords.map((c) => (
          <circle
            key={c.point.date}
            cx={c.x}
            cy={c.y}
            r={series.length <= 20 ? 3.5 : 2}
            fill="currentColor"
            className="text-theme-primary"
          />
        ))}
      </svg>

      <div className="flex items-center justify-between text-[11px] text-theme-text-muted">
        <span>{first.date}</span>
        <span>{series.length} observation point{series.length === 1 ? '' : 's'}</span>
        <span>{last.date}</span>
      </div>
    </div>
  );
});

export const AdminDashboardPage: React.FC = () => {
  const [demoMode, setDemoMode] = useState<AdminDemoMode>('GENUINE_ONLY');
  const [reportingCurrency, setReportingCurrency] = useState<string>('INR');
  const [draftStartDate, setDraftStartDate] = useState<string>('');
  const [draftEndDate, setDraftEndDate] = useState<string>('');
  const [appliedStartDate, setAppliedStartDate] = useState<string>('');
  const [appliedEndDate, setAppliedEndDate] = useState<string>('');
  const [dateError, setDateError] = useState<string | null>(null);

  const overviewQuery = useAdminDashboardOverview({
    demo_mode: demoMode,
    reporting_currency: reportingCurrency,
  });
  const hasLoadedOverviewRef = useRef(false);
  if (overviewQuery.data) {
    hasLoadedOverviewRef.current = true;
  }
  const hasLoadedOverview = hasLoadedOverviewRef.current;
  const allocationQuery = useAdminDashboardAllocation({
    demo_mode: demoMode,
    reporting_currency: reportingCurrency,
  });
  const growthQuery = useAdminDashboardGrowth({
    demo_mode: demoMode,
    reporting_currency: reportingCurrency,
    start_date: appliedStartDate || undefined,
    end_date: appliedEndDate || undefined,
  });
  const marketDataQuery = useAdminDashboardMarketData();

  const handleApplyDateRange = (e: React.FormEvent) => {
    e.preventDefault();
    if (draftStartDate && draftEndDate && draftStartDate > draftEndDate) {
      setDateError('Start date cannot be after end date.');
      return;
    }
    setDateError(null);
    setAppliedStartDate(draftStartDate);
    setAppliedEndDate(draftEndDate);
  };

  const handleClearDateRange = () => {
    setDateError(null);
    setDraftStartDate('');
    setDraftEndDate('');
    setAppliedStartDate('');
    setAppliedEndDate('');
  };

  if (!hasLoadedOverview && overviewQuery.isLoading) {
    return <LoadingState message="Loading platform administrative analytics..." />;
  }

  if (!hasLoadedOverview && overviewQuery.isError) {
    return (
      <ErrorState
        title="Unable to Load Admin Dashboard"
        message={
          overviewQuery.error instanceof ApiClientError
            ? overviewQuery.error.message
            : 'Failed to retrieve administrative platform overview.'
        }
        onRetry={() => overviewQuery.refetch()}
      />
    );
  }

  const overview = overviewQuery.data;
  const hasCompletenessWarnings = Boolean(
    overview &&
      (overview.valuation_status !== 'COMPLETE' ||
        overview.stale_fx_holdings_count > 0 ||
        overview.unverified_valuation_count > 0)
  );

  return (
    <div className="space-y-6">
      {/* Header & Scope Controls */}
      <div className="rounded-xl border border-theme-border bg-theme-card p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-lg bg-theme-primary/10 text-theme-primary">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-theme-text">Platform Analytics Dashboard</h2>
              <p className="text-xs text-theme-text-muted mt-0.5">
                Server-enforced dual-allowlist analytics · Reporting currency{' '}
                <strong className="text-theme-text">{overview?.reporting_currency || reportingCurrency}</strong> · As of{' '}
                <strong className="text-theme-text">{overview?.as_of_date || 'Loading...'}</strong>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="text-xs text-theme-text-muted flex items-center gap-2">
              <span>Dataset Scope</span>
              <select
                aria-label="Dataset Scope"
                value={demoMode}
                onChange={(e) => setDemoMode(e.target.value as AdminDemoMode)}
                className="rounded-lg border border-theme-border bg-theme-surface px-2.5 py-1.5 text-xs text-theme-text"
              >
                {Object.entries(DEMO_MODE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>

            <label className="text-xs text-theme-text-muted flex items-center gap-2">
              <span>Currency</span>
              <select
                aria-label="Reporting Currency"
                value={reportingCurrency}
                onChange={(e) => setReportingCurrency(e.target.value)}
                className="rounded-lg border border-theme-border bg-theme-surface px-2.5 py-1.5 text-xs text-theme-text"
              >
                {SUPPORTED_CURRENCIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {/* Demo Mode Disclosure Banner */}
        {overview && overview.includes_demo_data ? (
          <div
            role="status"
            className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200 flex items-center gap-2"
          >
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <span>
              <strong>Demo Data Included ({overview.demo_mode}):</strong> Displayed figures include seeded demo
              accounts and synthetic historical trajectories. Switch Dataset Scope to Genuine Users Only for
              live customer metrics.
            </span>
          </div>
        ) : null}

        {/* Completeness / FX / Snapshot Disclosure */}
        {overview && hasCompletenessWarnings ? (
          <div
            role="status"
            className="rounded-lg border border-sky-500/30 bg-sky-500/10 px-4 py-2.5 text-xs text-sky-200 space-y-1"
          >
            <div className="font-semibold flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-sky-400 shrink-0" />
              <span>Valuation Completeness Status: {overview.valuation_status}</span>
            </div>
            <div className="flex flex-wrap gap-4 text-[11px] opacity-90">
              {overview.missing_valuation_count > 0 ? (
                <span>Missing valuations: {overview.missing_valuation_count} active holdings excluded from AUM</span>
              ) : null}
              {overview.unconverted_holdings_count > 0 ? (
                <span>
                  Unconverted FX: {overview.unconverted_holdings_count} holdings (
                  {overview.missing_fx_currencies.join(', ')})
                </span>
              ) : null}
              {overview.stale_fx_holdings_count > 0 ? (
                <span>
                  Fallback FX (&le;7 days old): {overview.stale_fx_holdings_count} holdings (
                  {overview.stale_fx_currencies.join(', ')})
                </span>
              ) : null}
              {overview.unverified_valuation_count > 0 ? (
                <span>
                  Unverified positive holdings (lacking valuation snapshot): {overview.unverified_valuation_count}
                </span>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>

      {!overview ? (
        overviewQuery.isError ? (
          <ErrorState
            title="Unable to Load Admin Dashboard"
            message={
              overviewQuery.error instanceof ApiClientError
                ? overviewQuery.error.message
                : 'Failed to retrieve administrative platform overview.'
            }
            onRetry={() => overviewQuery.refetch()}
          />
        ) : (
          <LoadingState message="Loading platform administrative analytics..." />
        )
      ) : (
        <>
          {/* Platform Overview KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-2">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Scoped Users</span>
            <Users className="w-4 h-4 text-theme-primary" />
          </div>
          <div className="text-2xl font-bold text-theme-text tabular-nums">{overview.total_users}</div>
          <div className="text-xs text-theme-text-muted">
            {overview.genuine_users} genuine · {overview.demo_users} demo
          </div>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-2">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Portfolios</span>
            <Briefcase className="w-4 h-4 text-theme-primary" />
          </div>
          <div className="text-2xl font-bold text-theme-text tabular-nums">{overview.portfolio_count}</div>
          <div className="text-xs text-theme-text-muted">
            {overview.active_portfolio_count} active · {overview.archived_portfolio_count} archived
          </div>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-2">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Holdings Footprint</span>
            <Layers className="w-4 h-4 text-theme-primary" />
          </div>
          <div className="text-2xl font-bold text-theme-text tabular-nums">
            {overview.active_investment_count}
          </div>
          <div className="text-xs text-theme-text-muted">
            active · {overview.closed_investment_count} closed · {overview.hidden_investment_count} hidden
          </div>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-2">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Active Platform AUM</span>
            <TrendingUp className="w-4 h-4 text-theme-primary" />
          </div>
          <div className="text-2xl font-bold text-theme-text tabular-nums">
            {formatCurrencyDisplay(overview.total_aum, overview.reporting_currency)}
          </div>
          <div className="text-xs text-theme-text-muted">
            Closed holdings recorded: {formatCurrencyDisplay(overview.closed_aum, overview.reporting_currency)}
          </div>
        </div>
      </div>

      {/* Allocation & Historical Growth */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Asset Category Allocation */}
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-theme-text flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-theme-primary" />
                <span>Asset Category Allocation</span>
              </h3>
              <p className="text-[11px] text-theme-text-muted mt-0.5">
                Denominator scope: {allocationQuery.data?.denominator_scope || 'CONVERTED_ACTIVE_HOLDINGS'}
              </p>
            </div>
            {allocationQuery.data && !allocationQuery.data.is_complete ? (
              <span className="text-[11px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                {allocationQuery.data.valuation_status}
              </span>
            ) : null}
          </div>

          {allocationQuery.isLoading ? (
            <p className="text-xs text-theme-text-muted">Loading allocation breakdown...</p>
          ) : allocationQuery.isError ? (
            <div className="text-xs text-rose-400 flex items-center justify-between">
              <span>Unable to load asset allocation.</span>
              <Button type="button" size="sm" variant="secondary" onClick={() => allocationQuery.refetch()}>
                Retry
              </Button>
            </div>
          ) : allocationQuery.data && allocationQuery.data.categories.length > 0 ? (
            <div className="space-y-3">
              {allocationQuery.data.categories.map((cat) => (
                <Link
                  key={cat.key}
                  to={`/admin-panel/assets?category=${encodeURIComponent(cat.key)}&demo_mode=${demoMode}&reporting_currency=${reportingCurrency}`}
                  className="block space-y-1 rounded-lg p-1.5 -mx-1.5 hover:bg-theme-surface/60 transition-colors"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-theme-text">{cat.name}</span>
                    <span className="tabular-nums text-theme-text">
                      {formatCurrencyDisplay(cat.market_value, allocationQuery.data.reporting_currency)} (
                      {cat.percentage}%)
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-theme-surface overflow-hidden">
                    <div
                      className="h-full bg-theme-primary rounded-full"
                      style={{ width: `${Math.min(Number(cat.percentage) || 0, 100)}%` }}
                    />
                  </div>
                  <div className="text-[11px] text-theme-text-muted flex items-center justify-between">
                    <span>
                      {cat.holding_count} holding{cat.holding_count === 1 ? '' : 's'} across {cat.user_count} user
                      {cat.user_count === 1 ? '' : 's'}
                    </span>
                    <span className="text-theme-primary font-medium">View holders &rarr;</span>
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <p className="text-xs text-theme-text-muted py-4">
              No valued active holdings found for the selected scope.
            </p>
          )}
        </div>

        {/* Historical Valuation Growth */}
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-theme-text flex items-center gap-2">
                <Activity className="w-4 h-4 text-theme-primary" />
                <span>Historical Valuation Growth</span>
              </h3>
              <p className="text-[11px] text-theme-text-muted mt-0.5">
                {growthQuery.data?.valuation_nature === 'RECORDED_VALUATION_SNAPSHOTS'
                  ? 'Recorded valuation snapshots carried forward · Active investments scope'
                  : 'Recorded historical snapshots'}
                {growthQuery.data?.baseline_snapshot_count
                  ? ` · ${growthQuery.data.baseline_snapshot_count} pre-range baseline holding(s)`
                  : ''}
                {growthQuery.data?.missing_snapshot_holdings_count
                  ? ` · ${growthQuery.data.missing_snapshot_holdings_count} active holding(s) without snapshot history`
                  : ''}
              </p>
            </div>
            {growthQuery.data && !growthQuery.data.is_complete ? (
              <span className="text-[11px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                {growthQuery.data.unconverted_series_points} partial FX point(s)
              </span>
            ) : null}
          </div>

          <form onSubmit={handleApplyDateRange} className="flex flex-wrap items-end gap-2 text-xs">
            <label className="flex flex-col gap-1 text-theme-text-muted">
              <span>Start Date</span>
              <input
                type="date"
                aria-label="Growth Start Date"
                value={draftStartDate}
                onChange={(e) => setDraftStartDate(e.target.value)}
                className="rounded-lg border border-theme-border bg-theme-surface px-2 py-1 text-xs text-theme-text"
              />
            </label>
            <label className="flex flex-col gap-1 text-theme-text-muted">
              <span>End Date</span>
              <input
                type="date"
                aria-label="Growth End Date"
                value={draftEndDate}
                onChange={(e) => setDraftEndDate(e.target.value)}
                className="rounded-lg border border-theme-border bg-theme-surface px-2 py-1 text-xs text-theme-text"
              />
            </label>
            <Button type="submit" size="sm" variant="secondary">
              Apply Range
            </Button>
            {(appliedStartDate || appliedEndDate || draftStartDate || draftEndDate) && (
              <Button type="button" size="sm" variant="ghost" onClick={handleClearDateRange}>
                Reset
              </Button>
            )}
          </form>

          {dateError ? <p className="text-xs text-rose-400">{dateError}</p> : null}

          {growthQuery.isLoading ? (
            <p className="text-xs text-theme-text-muted">Loading historical valuation trajectory...</p>
          ) : growthQuery.isError ? (
            <div className="text-xs text-rose-400 flex items-center justify-between">
              <span>
                {growthQuery.error instanceof ApiClientError
                  ? growthQuery.error.message
                  : 'Unable to load historical valuation growth.'}
              </span>
              <Button type="button" size="sm" variant="secondary" onClick={() => growthQuery.refetch()}>
                Retry
              </Button>
            </div>
          ) : (
            <ValuationGrowthChart
              series={growthQuery.data?.series || []}
              currency={growthQuery.data?.reporting_currency || reportingCurrency}
            />
          )}
        </div>
      </div>

      {/* Aggregate Wealth Tiers, Portfolio Sizes, & Market Data Sync */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Wealth Tiers */}
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
          <h3 className="text-sm font-bold text-theme-text">Aggregate Wealth Tiers</h3>
          <p className="text-[11px] text-theme-text-muted">
            Aggregate user distribution in {overview.reporting_currency} (no customer PII exposed).
          </p>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">Under 5L</span>
              <span className="font-semibold tabular-nums text-theme-text">{overview.tier_distribution.under_5L}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">5L to 25L</span>
              <span className="font-semibold tabular-nums text-theme-text">
                {overview.tier_distribution['5L_to_25L']}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">25L to 1Cr</span>
              <span className="font-semibold tabular-nums text-theme-text">
                {overview.tier_distribution['25L_to_1Cr']}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">1Cr+</span>
              <span className="font-semibold tabular-nums text-theme-text">{overview.tier_distribution['1Cr_plus']}</span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-amber-300">Incomplete (Missing Val / FX)</span>
              <span className="font-semibold tabular-nums text-amber-300">
                {overview.tier_distribution.incomplete}
              </span>
            </div>
          </div>
        </div>

        {/* Portfolio Size Distribution */}
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
          <h3 className="text-sm font-bold text-theme-text">User Portfolio Footprint</h3>
          <p className="text-[11px] text-theme-text-muted">
            Distribution of users grouped by owned portfolio count.
          </p>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">0 Portfolios</span>
              <span className="font-semibold tabular-nums text-theme-text">
                {overview.portfolio_size_distribution.zero_portfolios}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">1 Portfolio</span>
              <span className="font-semibold tabular-nums text-theme-text">
                {overview.portfolio_size_distribution.one_portfolio}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-theme-border/60">
              <span className="text-theme-text-muted">2–3 Portfolios</span>
              <span className="font-semibold tabular-nums text-theme-text">
                {overview.portfolio_size_distribution.two_to_three_portfolios}
              </span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-theme-text-muted">4+ Portfolios</span>
              <span className="font-semibold tabular-nums text-theme-text">
                {overview.portfolio_size_distribution.four_plus_portfolios}
              </span>
            </div>
          </div>
        </div>

        {/* Market Data Sync Health */}
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-theme-text flex items-center gap-2">
              <Database className="w-4 h-4 text-theme-primary" />
              <span>Market-Data Sync Health</span>
            </h3>
          </div>

          {marketDataQuery.isLoading ? (
            <p className="text-xs text-theme-text-muted">Checking instrument coverage...</p>
          ) : marketDataQuery.isError ? (
            <div className="text-xs text-rose-400 flex items-center justify-between">
              <span>Unable to load market-data status.</span>
              <Button type="button" size="sm" variant="secondary" onClick={() => marketDataQuery.refetch()}>
                Retry
              </Button>
            </div>
          ) : marketDataQuery.data ? (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-theme-surface p-2 border border-theme-border">
                  <div className="text-lg font-bold text-emerald-400 tabular-nums">
                    {marketDataQuery.data.coverage_summary.fresh_count}
                  </div>
                  <div className="text-[11px] text-theme-text-muted">Fresh</div>
                </div>
                <div className="rounded-lg bg-theme-surface p-2 border border-theme-border">
                  <div className="text-lg font-bold text-amber-400 tabular-nums">
                    {marketDataQuery.data.coverage_summary.stale_count}
                  </div>
                  <div className="text-[11px] text-theme-text-muted">Stale</div>
                </div>
                <div className="rounded-lg bg-theme-surface p-2 border border-theme-border">
                  <div className="text-lg font-bold text-rose-400 tabular-nums">
                    {marketDataQuery.data.coverage_summary.missing_count}
                  </div>
                  <div className="text-[11px] text-theme-text-muted">Missing</div>
                </div>
              </div>

              <div className="text-[11px] text-theme-text-muted">
                Active Instruments: {marketDataQuery.data.coverage_summary.total_active_instruments} · Checked{' '}
                {formatExactTimestamp(marketDataQuery.data.checked_at)}
              </div>

              <div className="space-y-1.5 border-t border-theme-border pt-2">
                {Object.entries(marketDataQuery.data.scheduler_jobs).map(([jobName, state]) => (
                  <div key={jobName} className="flex items-center justify-between text-[11px]">
                    <span className="font-mono text-theme-text">{jobName}</span>
                    <span className="text-theme-text-muted">
                      {state.last_status || state.status || 'IDLE'}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      </div>
        </>
      )}
    </div>
  );
};
