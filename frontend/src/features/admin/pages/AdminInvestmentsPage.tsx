import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Coins, EyeOff, RefreshCw, Search } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { Button } from '@/shared/ui/Button';
import { useAdminInvestments } from '../hooks/useAdminInvestments';
import { AdminInvestmentsQueryParams } from '../types/adminPortfolioAsset';
import { formatExactTimestamp } from '../utils/formatActivity';

const CATEGORY_OPTIONS = [
  { value: '', label: 'Category: All' },
  { value: 'cash', label: 'Cash & Banking' },
  { value: 'fixed_income', label: 'Fixed Income' },
  { value: 'equity', label: 'Listed Equities' },
  { value: 'mutual_funds', label: 'Mutual Funds' },
  { value: 'gold', label: 'Gold & Metals' },
  { value: 'real_estate', label: 'Real Estate' },
  { value: 'crypto', label: 'Cryptocurrencies' },
];

const VALUATION_METHODS = [
  'MANUAL',
  'BANK_BALANCE',
  'MARKET_FEED',
  'MARKET_PRICE',
  'CONTRACTUAL',
  'CONTRACTUAL_CALCULATION',
  'NAV',
  'NAV_FEED',
  'APPRAISAL',
  'GOVERNMENT_REFERENCE',
  'USER_ESTIMATE',
];

const SUPPORTED_CURRENCIES = ['INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'SGD', 'CHF', 'AED'];

export const AdminInvestmentsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialCustomerId = searchParams.get('customer_id') || '';
  const initialPortfolioId = searchParams.get('portfolio_id') || '';

  const [searchInput, setSearchInput] = useState('');
  const [params, setParams] = useState<AdminInvestmentsQueryParams>({
    page: 1,
    page_size: 20,
    search: '',
    category: '',
    is_active: '',
    is_visible: '',
    valuation_method: '',
    currency: '',
    customer_id: initialCustomerId,
    portfolio_id: initialPortfolioId,
    ordering: '-created_at',
  });

  const { data, isLoading, isError, error, refetch, isFetching } = useAdminInvestments(params);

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
      is_active: '',
      is_visible: '',
      valuation_method: '',
      currency: '',
      customer_id: '',
      portfolio_id: '',
      ordering: '-created_at',
    });
  };

  const investments = data?.results || [];
  const totalCount = data?.count || 0;
  const currentPage = params.page || 1;
  const pageSize = params.page_size || 20;
  const totalPages = Math.max(Math.ceil(totalCount / pageSize), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">Investment Management</h2>
          <p className="text-sm text-theme-text-muted">
            Inspect cross-customer holdings, normalized acquisition dates, lifecycle states, and customer visibility.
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
              aria-label="Search investments"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by investment name, portfolio name, or customer name/email..."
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
            <option value="true">Active</option>
            <option value="false">Closed</option>
          </select>

          <select
            aria-label="Filter by visibility"
            value={params.is_visible || ''}
            onChange={(e) =>
              setParams((prev) => ({
                ...prev,
                is_visible: e.target.value as '' | 'true' | 'false',
                page: 1,
              }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Visibility: All</option>
            <option value="true">Visible</option>
            <option value="false">Hidden</option>
          </select>

          <select
            aria-label="Filter by valuation method"
            value={params.valuation_method || ''}
            onChange={(e) => setParams((prev) => ({ ...prev, valuation_method: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Valuation Method: All</option>
            {VALUATION_METHODS.map((vm) => (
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
            {SUPPORTED_CURRENCIES.map((curr) => (
              <option key={curr} value={curr}>
                {curr}
              </option>
            ))}
          </select>

          <select
            aria-label="Sort investments"
            value={params.ordering || '-created_at'}
            onChange={(e) => setParams((prev) => ({ ...prev, ordering: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="-created_at">Created (Newest)</option>
            <option value="created_at">Created (Oldest)</option>
            <option value="-current_value">Current Value (High to Low)</option>
            <option value="current_value">Current Value (Low to High)</option>
            <option value="-acquisition_date">Acquisition Date (Newest)</option>
            <option value="acquisition_date">Acquisition Date (Oldest)</option>
          </select>

          {(params.search ||
            params.category ||
            params.is_active ||
            params.is_visible ||
            params.valuation_method ||
            params.currency ||
            params.customer_id ||
            params.portfolio_id) && (
            <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
              Reset
            </Button>
          )}
        </div>
      </div>

      {isLoading && <LoadingState message="Loading investments..." />}

      {isError && (
        <ErrorState
          title="Unable to Load Investments"
          message={
            error instanceof ApiClientError
              ? error.message
              : 'An error occurred while retrieving administrative investments.'
          }
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !isError && investments.length === 0 && (
        <EmptyState
          title="No Matching Investments"
          description="No investments matched your active filters."
          icon={<Coins className="h-8 w-8 text-theme-text-muted" />}
          action={
            <Button type="button" variant="secondary" size="sm" onClick={handleReset}>
              Clear Filters
            </Button>
          }
        />
      )}

      {!isLoading && !isError && investments.length > 0 && (
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-card">
            <table className="min-w-full divide-y divide-theme-border text-sm">
              <thead className="bg-theme-surface/70 text-xs font-semibold uppercase tracking-wider text-theme-text-muted">
                <tr>
                  <th className="px-4 py-3 text-left">Investment</th>
                  <th className="px-4 py-3 text-left">Customer & Portfolio</th>
                  <th className="px-4 py-3 text-left">Category / Method</th>
                  <th className="px-4 py-3 text-right">Initial / Current</th>
                  <th className="px-4 py-3 text-left">Acquisition Date</th>
                  <th className="px-4 py-3 text-left">Lifecycle / Visibility</th>
                  <th className="px-4 py-3 text-left">Created / Updated</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-theme-border">
                {investments.map((inv) => (
                  <tr
                    key={inv.id}
                    tabIndex={0}
                    onClick={() => navigate(`/admin-panel/investments/${inv.id}`)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        navigate(`/admin-panel/investments/${inv.id}`);
                      }
                    }}
                    className="hover:bg-theme-surface/40 focus-visible:bg-theme-surface/40 cursor-pointer"
                  >
                    <td className="px-4 py-3">
                      <div className="font-medium text-theme-text">{inv.display_name}</div>
                      <div className="text-[11px] font-mono text-theme-text-muted">{inv.id}</div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="font-medium text-theme-text">{inv.customer.email}</div>
                      <div className="text-theme-text-muted">
                        {inv.portfolio.name}
                        {inv.portfolio.is_archived && (
                          <span className="ml-1 text-amber-500">(Archived)</span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="font-medium text-theme-text">
                        {inv.category} ({inv.asset_type})
                      </div>
                      <div className="text-theme-text-muted">{inv.valuation_method}</div>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-xs">
                      <div className="text-theme-text-muted">
                        Init: {inv.currency} {inv.initial_value ?? '—'}
                      </div>
                      <div className="font-semibold text-theme-text">
                        Curr: {inv.currency} {inv.current_value ?? '—'}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-theme-text-muted">
                      {inv.acquisition_date || '—'}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="flex flex-wrap gap-1">
                        <span
                          className={`rounded-full px-2 py-0.5 font-medium ${
                            inv.is_active
                              ? 'bg-emerald-500/10 text-emerald-500'
                              : 'bg-slate-500/10 text-theme-text-muted'
                          }`}
                        >
                          {inv.is_active ? 'Active' : 'Closed'}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
                            inv.is_visible
                              ? 'bg-theme-surface text-theme-text-muted'
                              : 'bg-amber-500/10 text-amber-500'
                          }`}
                        >
                          {!inv.is_visible && <EyeOff className="h-3 w-3" />}
                          {inv.is_visible ? 'Visible' : 'Hidden'}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-[11px] text-theme-text-muted">
                      <div>C: {formatExactTimestamp(inv.created_at)}</div>
                      <div>U: {formatExactTimestamp(inv.updated_at)}</div>
                    </td>
                    <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                      <Link
                        to={`/admin-panel/investments/${inv.id}`}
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
              <span className="font-semibold text-theme-text">{totalPages}</span> ({totalCount} total investments)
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
