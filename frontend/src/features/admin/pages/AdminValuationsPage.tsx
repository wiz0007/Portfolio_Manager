import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw, Search, TrendingUp } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { AdminPaginationBar } from '../components/AdminPaginationBar';
import {
  ADMIN_CATEGORY_OPTIONS,
  ADMIN_SUPPORTED_CURRENCIES,
  ADMIN_VALUATION_METHODS,
} from '../constants/adminFilterOptions';
import { useAdminValuations } from '../hooks/useAdminOperations';
import { AdminValuationsQueryParams } from '../types/adminOperations';
import { formatCurrencyAmount, formatExactTimestamp } from '../utils/formatActivity';

export const AdminValuationsPage: React.FC = () => {
  const [searchInput, setSearchInput] = useState('');
  const [params, setParams] = useState<AdminValuationsQueryParams>({
    page: 1,
    page_size: 20,
    search: '',
    category: '',
    valuation_method: '',
    currency: '',
    demo_mode: 'ALL',
    date_from: '',
    date_to: '',
    ordering: '-valuation_date',
  });

  const { data, isLoading, isError, error, refetch, isFetching } = useAdminValuations(params);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setParams((prev) => ({ ...prev, search: searchInput.trim(), page: 1 }));
  };

  const handleReset = () => {
    setSearchInput('');
    setParams({
      page: 1,
      page_size: 20,
      search: '',
      category: '',
      valuation_method: '',
      currency: '',
      demo_mode: 'ALL',
      date_from: '',
      date_to: '',
      ordering: '-valuation_date',
    });
  };

  const valuations = data?.results || [];
  const totalCount = data?.count || 0;
  const currentPage = params.page || 1;
  const pageSize = params.page_size || 20;
  const totalPages = Math.max(Math.ceil(totalCount / pageSize), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">Global Valuation Snapshots</h2>
          <p className="text-sm text-theme-text-muted">
            Inspect historical and market-feed valuations across all customer holdings, methods, and currencies.
          </p>
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={() => refetch()} disabled={isFetching}>
          <RefreshCw className={`h-4 w-4 mr-1.5 ${isFetching ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      <div className="rounded-xl border border-theme-border bg-theme-surface p-4 space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row gap-2">
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-theme-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              aria-label="Search valuations"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by investment name, portfolio, customer email/name, or reference..."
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
            {ADMIN_CATEGORY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by valuation method"
            value={params.valuation_method || ''}
            onChange={(e) =>
              setParams((prev) => ({ ...prev, valuation_method: e.target.value, page: 1 }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Method: All</option>
            {ADMIN_VALUATION_METHODS.map((vm) => (
              <option key={vm} value={vm}>
                {vm}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by currency"
            value={params.currency || ''}
            onChange={(e) => setParams((prev) => ({ ...prev, currency: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Currency: All</option>
            {ADMIN_SUPPORTED_CURRENCIES.map((curr) => (
              <option key={curr} value={curr}>
                {curr}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by account type"
            value={params.demo_mode || 'ALL'}
            onChange={(e) =>
              setParams((prev) => ({
                ...prev,
                demo_mode: e.target.value as 'ALL' | 'GENUINE' | 'DEMO',
                page: 1,
              }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="ALL">Users: All</option>
            <option value="GENUINE">Users: Genuine</option>
            <option value="DEMO">Users: Demo</option>
          </select>

          <label className="flex items-center gap-1.5 text-xs text-theme-text-muted">
            <span>From</span>
            <input
              type="date"
              aria-label="Valuation date from"
              value={params.date_from || ''}
              onChange={(e) => setParams((prev) => ({ ...prev, date_from: e.target.value, page: 1 }))}
              className="rounded-lg border border-theme-border bg-theme-card px-2 py-1 text-xs text-theme-text"
            />
          </label>

          <label className="flex items-center gap-1.5 text-xs text-theme-text-muted">
            <span>To</span>
            <input
              type="date"
              aria-label="Valuation date to"
              value={params.date_to || ''}
              onChange={(e) => setParams((prev) => ({ ...prev, date_to: e.target.value, page: 1 }))}
              className="rounded-lg border border-theme-border bg-theme-card px-2 py-1 text-xs text-theme-text"
            />
          </label>

          <select
            aria-label="Sort valuations"
            value={params.ordering || '-valuation_date'}
            onChange={(e) => setParams((prev) => ({ ...prev, ordering: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="-valuation_date">Valuation Date (Newest)</option>
            <option value="valuation_date">Valuation Date (Oldest)</option>
            <option value="-amount">Amount (High to Low)</option>
            <option value="amount">Amount (Low to High)</option>
            <option value="-created_at">Recorded (Newest)</option>
          </select>

          {(params.search ||
            params.category ||
            params.valuation_method ||
            params.currency ||
            params.demo_mode !== 'ALL' ||
            params.date_from ||
            params.date_to) && (
            <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
              Reset
            </Button>
          )}
        </div>
      </div>

      {isLoading && <LoadingState message="Loading valuation snapshots..." />}

      {isError && (
        <ErrorState
          title="Unable to Load Valuations"
          message={
            error instanceof ApiClientError
              ? error.message
              : 'An error occurred while retrieving global valuations.'
          }
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !isError && valuations.length === 0 && (
        <EmptyState
          title="No Matching Valuations"
          description="No valuation snapshots matched your current filters."
          icon={<TrendingUp className="h-8 w-8 text-theme-text-muted" />}
        />
      )}

      {!isLoading && !isError && valuations.length > 0 && (
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-surface">
            <table className="min-w-full divide-y divide-theme-border text-sm">
              <thead className="bg-theme-card/70 text-xs uppercase text-theme-text-muted">
                <tr>
                  <th className="px-4 py-3 text-left font-semibold">Valuation Date</th>
                  <th className="px-4 py-3 text-left font-semibold">Investment</th>
                  <th className="px-4 py-3 text-left font-semibold">Owner / Portfolio</th>
                  <th className="px-4 py-3 text-left font-semibold">Method &amp; Source</th>
                  <th className="px-4 py-3 text-right font-semibold">Amount</th>
                  <th className="px-4 py-3 text-left font-semibold">Recorded</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-theme-border">
                {valuations.map((val) => (
                  <tr key={val.id} className="hover:bg-theme-card/40 transition-colors">
                    <td className="px-4 py-3 text-xs text-theme-text">
                      <div className="font-semibold">{val.valuation_date || '—'}</div>
                      {val.observed_at && (
                        <div className="text-[11px] text-theme-text-muted">
                          Obs: {formatExactTimestamp(val.observed_at)}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <Link
                        to={`/admin-panel/investments/${val.investment.id}`}
                        className="font-semibold text-theme-primary hover:underline"
                      >
                        {val.investment.display_name}
                      </Link>
                      <div className="text-theme-text-muted">
                        {val.investment.category} ({val.investment.asset_type})
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <Link
                        to={`/admin-panel/users/${val.owner.id}`}
                        className="font-medium text-theme-text hover:text-theme-primary hover:underline"
                      >
                        {val.owner.full_name || val.owner.email}
                      </Link>
                      {val.owner.is_demo && (
                        <span className="ml-1.5 rounded-full bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-500">
                          Demo
                        </span>
                      )}
                      <div>
                        <Link
                          to={`/admin-panel/portfolios/${val.portfolio.id}`}
                          className="text-theme-text-muted hover:text-theme-primary hover:underline"
                        >
                          {val.portfolio.name}
                        </Link>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="font-medium text-theme-text">{val.valuation_method}</div>
                      <div className="text-theme-text-muted">
                        {val.source || '—'}
                        {val.source_reference ? ` · ${val.source_reference}` : ''}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-xs font-semibold text-theme-text">
                      {formatCurrencyAmount(val.amount, val.currency)}
                    </td>
                    <td className="px-4 py-3 text-[11px] text-theme-text-muted">
                      <div>{formatExactTimestamp(val.created_at)}</div>
                      {val.created_by_email && <div>by {val.created_by_email}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <AdminPaginationBar
            currentPage={currentPage}
            totalPages={totalPages}
            totalCount={totalCount}
            itemLabel="valuations"
            hasPrevious={Boolean(data?.previous)}
            hasNext={Boolean(data?.next)}
            onPageChange={(nextPage) => setParams((prev) => ({ ...prev, page: nextPage }))}
          />
        </div>
      )}
    </div>
  );
};
