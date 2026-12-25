import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ChevronDown, ChevronRight, Layers, RefreshCw, Search, Users } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { useAdminAssetBreakdown } from '../hooks/useAdminInvestments';
import { AdminAssetBreakdownQueryParams } from '../types/adminPortfolioAsset';
import { formatCurrencyAmount } from '../utils/formatActivity';

const CATEGORY_OPTIONS = [
  { value: '', label: 'Category: All' },
  { value: 'crypto', label: 'Cryptocurrencies' },
  { value: 'equity', label: 'Listed Equities' },
  { value: 'mutual_funds', label: 'Mutual Funds' },
  { value: 'fixed_income', label: 'Fixed Income' },
  { value: 'gold', label: 'Gold & Metals' },
  { value: 'cash', label: 'Cash & Banking' },
  { value: 'real_estate', label: 'Real Estate' },
];

const SUPPORTED_CURRENCIES = ['INR', 'USD', 'EUR', 'GBP', 'AED'];

export const AdminAssetsBreakdownPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const urlCategory = searchParams.get('category') || '';
  const urlCurrency = searchParams.get('reporting_currency') || 'INR';
  const urlDemoMode = (searchParams.get('demo_mode') || 'COMBINED') as 'COMBINED' | 'GENUINE_ONLY' | 'DEMO_ONLY';
  const urlSearch = searchParams.get('search') || '';

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [expandedKeys, setExpandedKeys] = useState<Record<string, boolean>>({});
  const [params, setParams] = useState<AdminAssetBreakdownQueryParams>({
    page: 1,
    page_size: 20,
    search: urlSearch,
    category: urlCategory,
    demo_mode: ['COMBINED', 'GENUINE_ONLY', 'DEMO_ONLY'].includes(urlDemoMode) ? urlDemoMode : 'COMBINED',
    is_active: '',
    reporting_currency: SUPPORTED_CURRENCIES.includes(urlCurrency) ? urlCurrency : 'INR',
    ordering: '-total_current_value',
  });

  useEffect(() => {
    setParams((prev) => ({
      ...prev,
      category: urlCategory,
      reporting_currency: SUPPORTED_CURRENCIES.includes(urlCurrency) ? urlCurrency : prev.reporting_currency,
      demo_mode: ['COMBINED', 'GENUINE_ONLY', 'DEMO_ONLY'].includes(urlDemoMode) ? urlDemoMode : prev.demo_mode,
      search: urlSearch,
      page: 1,
    }));
    setSearchInput(urlSearch);
  }, [urlCategory, urlCurrency, urlDemoMode, urlSearch]);

  const { data, isLoading, isError, error, refetch, isFetching } = useAdminAssetBreakdown(params);

  const assets = data?.results || [];
  const totalCount = data?.count || 0;
  const currentPage = params.page || 1;
  const pageSize = params.page_size || 20;
  const totalPages = Math.max(Math.ceil(totalCount / pageSize), 1);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setParams((prev) => ({ ...prev, search: searchInput.trim(), page: 1 }));
  };

  const handleReset = () => {
    setSearchInput('');
    setExpandedKeys({});
    setParams({
      page: 1,
      page_size: 20,
      search: '',
      category: '',
      demo_mode: 'COMBINED',
      is_active: '',
      reporting_currency: 'INR',
      ordering: '-total_current_value',
    });
  };

  const toggleExpanded = (assetKey: string) => {
    setExpandedKeys((prev) => ({ ...prev, [assetKey]: !prev[assetKey] }));
  };

  const allExpanded = assets.length > 0 && assets.every((a) => expandedKeys[a.asset_key]);
  const handleToggleExpandAll = () => {
    const nextState = !allExpanded;
    const nextMap: Record<string, boolean> = {};
    for (const item of assets) {
      nextMap[item.asset_key] = nextState;
    }
    setExpandedKeys(nextMap);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">Asset Holdings &amp; User Breakdown</h2>
          <p className="text-sm text-theme-text-muted">
            Inspect each asset on the platform and see which specific users hold it, exact quantities, and share of holdings.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {assets.length > 0 && (
            <Button type="button" variant="secondary" size="sm" onClick={handleToggleExpandAll}>
              {allExpanded ? 'Collapse All' : 'Expand All Holders'}
            </Button>
          )}
          <Button type="button" variant="secondary" size="sm" onClick={() => refetch()} disabled={isFetching}>
            <RefreshCw className={`h-4 w-4 mr-1.5 ${isFetching ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Filters */}
      <div className="rounded-xl border border-theme-border bg-theme-surface p-4 space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row gap-2">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-theme-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              aria-label="Search assets or users"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by symbol, asset name, bank, scheme, or user email/name..."
              className="w-full rounded-lg border border-theme-border bg-theme-card pl-9 pr-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
            />
          </div>
          <Button type="submit" variant="primary" size="sm">
            Search
          </Button>
        </form>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by asset category"
            value={params.category || ''}
            onChange={(e) => setParams((prev) => ({ ...prev, category: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            {CATEGORY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by dataset scope"
            value={params.demo_mode || 'COMBINED'}
            onChange={(e) =>
              setParams((prev) => ({
                ...prev,
                demo_mode: e.target.value as 'COMBINED' | 'GENUINE_ONLY' | 'DEMO_ONLY',
                page: 1,
              }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="COMBINED">Users: All (Genuine + Demo)</option>
            <option value="GENUINE_ONLY">Users: Genuine Only</option>
            <option value="DEMO_ONLY">Users: Demo Only</option>
          </select>

          <select
            aria-label="Filter by lifecycle status"
            value={params.is_active || ''}
            onChange={(e) =>
              setParams((prev) => ({
                ...prev,
                is_active: e.target.value as '' | 'true' | 'false',
                page: 1,
              }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Lifecycle: All</option>
            <option value="true">Active Only</option>
            <option value="false">Closed Only</option>
          </select>

          <select
            aria-label="Select reporting currency"
            value={params.reporting_currency || 'INR'}
            onChange={(e) => setParams((prev) => ({ ...prev, reporting_currency: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            {SUPPORTED_CURRENCIES.map((c) => (
              <option key={c} value={c}>
                Currency: {c}
              </option>
            ))}
          </select>

          <select
            aria-label="Sort asset groups"
            value={params.ordering || '-total_current_value'}
            onChange={(e) => setParams((prev) => ({ ...prev, ordering: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="-total_current_value">Total Value (High to Low)</option>
            <option value="total_current_value">Total Value (Low to High)</option>
            <option value="-holder_count">Most Holders</option>
            <option value="asset_label">Asset Name (A-Z)</option>
          </select>

          {(params.search || params.category || params.is_active || params.demo_mode !== 'COMBINED') && (
            <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
              Reset
            </Button>
          )}
        </div>
      </div>

      {/* Summary Cards */}
      {data?.summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-xl border border-theme-border bg-theme-card p-4">
            <div className="text-xs text-theme-text-muted">Unique Assets</div>
            <div className="mt-1 text-xl font-bold text-theme-text tabular-nums">{data.summary.unique_assets}</div>
          </div>
          <div className="rounded-xl border border-theme-border bg-theme-card p-4">
            <div className="text-xs text-theme-text-muted">Distinct Holders</div>
            <div className="mt-1 text-xl font-bold text-theme-text tabular-nums">{data.summary.distinct_holders}</div>
          </div>
          <div className="rounded-xl border border-theme-border bg-theme-card p-4">
            <div className="text-xs text-theme-text-muted">Holding Positions</div>
            <div className="mt-1 text-xl font-bold text-theme-text tabular-nums">{data.summary.total_holdings}</div>
          </div>
          <div className="rounded-xl border border-theme-border bg-theme-card p-4">
            <div className="text-xs text-theme-text-muted">Combined Current Value</div>
            <div className="mt-1 text-xl font-bold text-theme-text tabular-nums">
              {formatCurrencyAmount(data.summary.total_current_value, data.reporting_currency)}
            </div>
            {data.summary.unconverted_holdings_count > 0 && (
              <div className="text-[11px] text-amber-400">
                {data.summary.unconverted_holdings_count} position(s) missing FX
              </div>
            )}
          </div>
        </div>
      )}

      {isLoading && <LoadingState message="Loading asset holdings and user breakdown..." />}

      {isError && (
        <ErrorState
          title="Unable to Load Asset Breakdown"
          message={
            error instanceof ApiClientError
              ? error.message
              : 'An error occurred while loading asset holdings by user.'
          }
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !isError && assets.length === 0 && (
        <EmptyState
          title="No Matching Asset Holdings"
          description="No assets or user holdings matched your active filters."
          icon={<Layers className="h-8 w-8 text-theme-text-muted" />}
          action={
            <Button type="button" variant="secondary" size="sm" onClick={handleReset}>
              Clear Filters
            </Button>
          }
        />
      )}

      {!isLoading && !isError && assets.length > 0 && (
        <div className="space-y-4">
          {assets.map((asset) => {
            const isOpen = Boolean(expandedKeys[asset.asset_key]);
            return (
              <div
                key={asset.asset_key}
                className="rounded-xl border border-theme-border bg-theme-card overflow-hidden"
              >
                <div className="p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
                  <div className="flex items-start gap-3">
                    <button
                      type="button"
                      onClick={() => toggleExpanded(asset.asset_key)}
                      aria-expanded={isOpen}
                      aria-label={`Toggle holders for ${asset.asset_label}`}
                      className="mt-0.5 p-1 rounded-lg border border-theme-border bg-theme-surface text-theme-text hover:border-theme-primary"
                    >
                      {isOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                    </button>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-base font-bold text-theme-text">{asset.asset_label}</h3>
                        <span className="rounded-full bg-theme-primary-subtle px-2.5 py-0.5 text-[11px] font-medium text-theme-primary">
                          {asset.category_label}
                        </span>
                      </div>
                      <div className="text-xs text-theme-text-muted mt-0.5">
                        {asset.sublabel}
                        {asset.total_quantity && (
                          <>
                            {' '}
                            &middot; Total Qty:{' '}
                            <strong className="text-theme-text tabular-nums">
                              {asset.total_quantity} {asset.unit_label}
                            </strong>
                          </>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-6">
                    <div className="text-left sm:text-right">
                      <div className="text-[11px] text-theme-text-muted">Holders / Positions</div>
                      <div className="text-sm font-semibold text-theme-text inline-flex items-center gap-1.5">
                        <Users className="h-3.5 w-3.5 text-theme-primary" />
                        <span>
                          {asset.holder_count} user{asset.holder_count === 1 ? '' : 's'} ({asset.holding_count})
                        </span>
                      </div>
                    </div>

                    <div className="text-left sm:text-right">
                      <div className="text-[11px] text-theme-text-muted">Total Initial / Current</div>
                      <div className="text-sm font-bold text-theme-text tabular-nums">
                        {formatCurrencyAmount(asset.total_current_value, asset.reporting_currency)}
                      </div>
                      <div className="text-[11px] text-theme-text-muted tabular-nums">
                        Init: {formatCurrencyAmount(asset.total_initial_value, asset.reporting_currency)}
                      </div>
                    </div>

                    <Button
                      type="button"
                      variant={isOpen ? 'primary' : 'secondary'}
                      size="sm"
                      onClick={() => toggleExpanded(asset.asset_key)}
                    >
                      {isOpen ? 'Hide Holders' : `View ${asset.holder_count} Holder${asset.holder_count === 1 ? '' : 's'}`}
                    </Button>
                  </div>
                </div>

                {isOpen && (
                  <div className="border-t border-theme-border bg-theme-surface/40 overflow-x-auto">
                    <table className="min-w-full divide-y divide-theme-border text-xs">
                      <thead className="bg-theme-surface/80 text-[11px] uppercase tracking-wider text-theme-text-muted">
                        <tr>
                          <th className="px-4 py-2.5 text-left">User</th>
                          <th className="px-4 py-2.5 text-left">Portfolio &amp; Holding</th>
                          <th className="px-4 py-2.5 text-right">Quantity / Units</th>
                          <th className="px-4 py-2.5 text-right">Initial Value</th>
                          <th className="px-4 py-2.5 text-right">Current Value</th>
                          <th className="px-4 py-2.5 text-left">Share</th>
                          <th className="px-4 py-2.5 text-left">State</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-theme-border">
                        {asset.holders.map((holder) => (
                          <tr key={holder.investment_id} className="hover:bg-theme-surface/50">
                            <td className="px-4 py-2.5">
                              <Link
                                to={`/admin-panel/users/${holder.user.id}`}
                                className="font-semibold text-theme-primary hover:underline"
                              >
                                {holder.user.full_name || holder.user.email}
                              </Link>
                              <div className="text-[11px] text-theme-text-muted flex items-center gap-1.5">
                                <span>{holder.user.email}</span>
                                {holder.user.is_demo && (
                                  <span className="rounded px-1.5 py-0.2 bg-theme-surface border border-theme-border text-[10px]">
                                    Demo
                                  </span>
                                )}
                              </div>
                            </td>
                            <td className="px-4 py-2.5">
                              <div>
                                <Link
                                  to={`/admin-panel/investments/${holder.investment_id}`}
                                  className="font-medium text-theme-text hover:text-theme-primary hover:underline"
                                >
                                  {holder.display_name}
                                </Link>
                              </div>
                              {holder.portfolio.id && (
                                <Link
                                  to={`/admin-panel/portfolios/${holder.portfolio.id}`}
                                  className="text-[11px] text-theme-text-muted hover:text-theme-primary hover:underline"
                                >
                                  {holder.portfolio.name}
                                </Link>
                              )}
                            </td>
                            <td className="px-4 py-2.5 text-right font-mono text-theme-text">
                              {holder.quantity ? `${holder.quantity} ${holder.unit_label}`.trim() : '—'}
                            </td>
                            <td className="px-4 py-2.5 text-right tabular-nums text-theme-text-secondary">
                              {formatCurrencyAmount(holder.initial_value, holder.currency)}
                            </td>
                            <td className="px-4 py-2.5 text-right tabular-nums font-semibold text-theme-text">
                              <div>{formatCurrencyAmount(holder.current_value, holder.currency)}</div>
                              {holder.currency !== asset.reporting_currency && holder.reporting_current_value && (
                                <div className="text-[10px] font-normal text-theme-text-muted">
                                  &asymp; {formatCurrencyAmount(holder.reporting_current_value, asset.reporting_currency)}
                                </div>
                              )}
                            </td>
                            <td className="px-4 py-2.5 min-w-[110px]">
                              <div className="text-[11px] font-mono text-theme-text">{holder.share_percentage}%</div>
                              <div className="mt-1 h-1.5 w-20 rounded-full bg-theme-surface overflow-hidden">
                                <div
                                  className="h-full bg-theme-primary rounded-full"
                                  style={{ width: `${Math.min(Number(holder.share_percentage) || 0, 100)}%` }}
                                />
                              </div>
                            </td>
                            <td className="px-4 py-2.5">
                              <span
                                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                                  holder.is_active
                                    ? 'bg-emerald-500/10 text-emerald-500'
                                    : 'bg-slate-500/10 text-theme-text-muted'
                                }`}
                              >
                                {holder.is_active ? 'Active' : 'Closed'}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            );
          })}

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs text-theme-text-muted">
            <div>
              Showing page <span className="font-semibold text-theme-text">{currentPage}</span> of{' '}
              <span className="font-semibold text-theme-text">{totalPages}</span> ({totalCount} unique assets)
            </div>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!data?.previous || currentPage <= 1}
                onClick={() => setParams((prev) => ({ ...prev, page: Math.max((prev.page || 1) - 1, 1) }))}
              >
                Previous
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!data?.next || currentPage >= totalPages}
                onClick={() => setParams((prev) => ({ ...prev, page: (prev.page || 1) + 1 }))}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
