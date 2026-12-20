import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Briefcase, EyeOff, RefreshCw, Search } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { Button } from '@/shared/ui/Button';
import { useAdminPortfolios } from '../hooks/useAdminPortfolios';
import { AdminPortfoliosQueryParams } from '../types/adminPortfolioAsset';
import { formatExactTimestamp } from '../utils/formatActivity';

const SUPPORTED_CURRENCIES = ['INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'SGD', 'CHF', 'AED'];

export const AdminPortfoliosPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialCustomerId = searchParams.get('customer_id') || '';

  const [searchInput, setSearchInput] = useState('');
  const [params, setParams] = useState<AdminPortfoliosQueryParams>({
    page: 1,
    page_size: 20,
    search: '',
    status: '',
    currency: '',
    customer_id: initialCustomerId,
    ordering: '-created_at',
  });

  const { data, isLoading, isError, error, refetch, isFetching } = useAdminPortfolios(params);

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
      status: '',
      currency: '',
      customer_id: '',
      ordering: '-created_at',
    });
  };

  const portfolios = data?.results || [];
  const totalCount = data?.count || 0;
  const currentPage = params.page || 1;
  const pageSize = params.page_size || 20;
  const totalPages = Math.max(Math.ceil(totalCount / pageSize), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">Portfolio Management</h2>
          <p className="text-sm text-theme-text-muted">
            Inspect customer portfolios, aggregated valuations, hidden holdings counts, and archival lifecycle.
          </p>
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={() => refetch()} disabled={isFetching}>
          <RefreshCw className={`h-4 w-4 mr-1.5 ${isFetching ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      <div className="rounded-xl border border-theme-border bg-theme-surface p-4 space-y-3">
        <div className="flex flex-col lg:flex-row gap-3">
          <form onSubmit={handleSearchSubmit} className="flex-1 flex gap-2">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-theme-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                aria-label="Search portfolios by name, customer name, or email"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search by portfolio name, customer name, or email..."
                className="w-full rounded-lg border border-theme-border bg-theme-card pl-9 pr-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
              />
            </div>
            <Button type="submit" variant="primary" size="sm">
              Search
            </Button>
          </form>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by portfolio status"
              value={params.status || ''}
              onChange={(e) =>
                setParams((prev) => ({
                  ...prev,
                  status: e.target.value as '' | 'active' | 'archived',
                  page: 1,
                }))
              }
              className="rounded-lg border border-theme-border bg-theme-card px-3 py-2 text-xs text-theme-text"
            >
              <option value="">Status: All</option>
              <option value="active">Active Only</option>
              <option value="archived">Archived Only</option>
            </select>

            <select
              aria-label="Filter by base currency"
              value={params.currency || ''}
              onChange={(e) => setParams((prev) => ({ ...prev, currency: e.target.value, page: 1 }))}
              className="rounded-lg border border-theme-border bg-theme-card px-3 py-2 text-xs text-theme-text"
            >
              <option value="">Currency: All</option>
              {SUPPORTED_CURRENCIES.map((curr) => (
                <option key={curr} value={curr}>
                  {curr}
                </option>
              ))}
            </select>

            <select
              aria-label="Sort portfolios"
              value={params.ordering || '-created_at'}
              onChange={(e) => setParams((prev) => ({ ...prev, ordering: e.target.value, page: 1 }))}
              className="rounded-lg border border-theme-border bg-theme-card px-3 py-2 text-xs text-theme-text"
            >
              <option value="-created_at">Created (Newest)</option>
              <option value="created_at">Created (Oldest)</option>
              <option value="-updated_at">Updated (Newest)</option>
              <option value="updated_at">Updated (Oldest)</option>
              <option value="-current_valuation">Valuation (High to Low)</option>
              <option value="current_valuation">Valuation (Low to High)</option>
              <option value="-investment_count">Investments (High to Low)</option>
              <option value="investment_count">Investments (Low to High)</option>
            </select>

            {(params.search || params.status || params.currency || params.customer_id) && (
              <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
                Reset Filters
              </Button>
            )}
          </div>
        </div>
      </div>

      {isLoading && <LoadingState message="Loading customer portfolios..." />}

      {isError && (
        <ErrorState
          title="Unable to Load Portfolios"
          message={
            error instanceof ApiClientError
              ? error.message
              : 'An error occurred while retrieving administrative portfolio records.'
          }
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !isError && portfolios.length === 0 && (
        <EmptyState
          title="No Matching Portfolios"
          description="No portfolios matched your current search or filter criteria."
          icon={<Briefcase className="h-8 w-8 text-theme-text-muted" />}
          action={
            <Button type="button" variant="secondary" size="sm" onClick={handleReset}>
              Clear Filters
            </Button>
          }
        />
      )}

      {!isLoading && !isError && portfolios.length > 0 && (
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-card">
            <table className="min-w-full divide-y divide-theme-border text-sm">
              <thead className="bg-theme-surface/70 text-xs font-semibold uppercase tracking-wider text-theme-text-muted">
                <tr>
                  <th className="px-4 py-3 text-left">Portfolio</th>
                  <th className="px-4 py-3 text-left">Customer</th>
                  <th className="px-4 py-3 text-left">Currency</th>
                  <th className="px-4 py-3 text-right">Holdings (T/A/C/H)</th>
                  <th className="px-4 py-3 text-right">Current Valuation</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  <th className="px-4 py-3 text-left">Created / Updated</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-theme-border">
                {portfolios.map((portfolio) => (
                  <tr
                    key={portfolio.id}
                    tabIndex={0}
                    className="hover:bg-theme-surface/40 focus-visible:bg-theme-surface/40 cursor-pointer transition-colors"
                    onClick={() => navigate(`/admin-panel/portfolios/${portfolio.id}`)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        navigate(`/admin-panel/portfolios/${portfolio.id}`);
                      }
                    }}
                  >
                    <td className="px-4 py-3">
                      <div className="font-medium text-theme-text">{portfolio.name}</div>
                      <div className="text-xs font-mono text-theme-text-muted">{portfolio.id}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-theme-text">
                        {portfolio.customer.full_name || 'Unnamed User'}
                      </div>
                      <div className="text-xs text-theme-text-muted">{portfolio.customer.email}</div>
                    </td>
                    <td className="px-4 py-3 font-medium text-theme-text">{portfolio.base_currency}</td>
                    <td className="px-4 py-3 text-right tabular-nums text-xs text-theme-text">
                      <span className="font-semibold">{portfolio.total_investment_count}</span>
                      <span className="text-theme-text-muted">
                        {' '}
                        ({portfolio.active_investment_count}A / {portfolio.closed_investment_count}C
                        {portfolio.hidden_investment_count > 0 && (
                          <span className="inline-flex items-center gap-0.5 text-amber-500 ml-1">
                            / <EyeOff className="h-3 w-3 inline" /> {portfolio.hidden_investment_count}
                          </span>
                        )}
                        )
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums font-semibold text-theme-text">
                      <div>
                        {portfolio.base_currency} {portfolio.current_valuation}
                      </div>
                      <div className="text-[11px] font-normal text-theme-text-muted">
                        Active holdings in {portfolio.base_currency}
                        {portfolio.reporting_currency &&
                          portfolio.base_currency !== portfolio.reporting_currency &&
                          (portfolio.reporting_valuation
                            ? ` (${portfolio.reporting_currency} ${portfolio.reporting_valuation})`
                            : ` (${portfolio.reporting_currency} FX incomplete)`)}
                      </div>
                      {portfolio.unconverted_holdings_count > 0 && (
                        <div className="text-[11px] font-normal text-amber-500">
                          {portfolio.unconverted_holdings_count} unconverted
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          portfolio.is_archived
                            ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
                            : 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
                        }`}
                      >
                        {portfolio.is_archived ? 'Archived' : 'Active'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-theme-text-muted">
                      <div>Created: {formatExactTimestamp(portfolio.created_at)}</div>
                      <div>Updated: {formatExactTimestamp(portfolio.updated_at)}</div>
                    </td>
                    <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                      <Link
                        to={`/admin-panel/portfolios/${portfolio.id}`}
                        className="text-xs font-medium text-theme-primary hover:underline"
                      >
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs text-theme-text-muted">
            <div>
              Showing page <span className="font-semibold text-theme-text">{currentPage}</span> of{' '}
              <span className="font-semibold text-theme-text">{totalPages}</span> ({totalCount} total portfolios)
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
