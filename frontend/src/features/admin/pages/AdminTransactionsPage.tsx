import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeftRight, RefreshCw, RotateCcw, Search } from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { AdminPaginationBar } from '../components/AdminPaginationBar';
import {
  ADMIN_CATEGORY_OPTIONS,
  ADMIN_SUPPORTED_CURRENCIES,
  ADMIN_TRANSACTION_TYPES,
} from '../constants/adminFilterOptions';
import { useAdminTransactions } from '../hooks/useAdminOperations';
import { AdminTransactionsQueryParams } from '../types/adminOperations';
import { formatCurrencyAmount, formatExactTimestamp } from '../utils/formatActivity';

export const AdminTransactionsPage: React.FC = () => {
  const [searchInput, setSearchInput] = useState('');
  const [params, setParams] = useState<AdminTransactionsQueryParams>({
    page: 1,
    page_size: 20,
    search: '',
    transaction_type: '',
    category: '',
    currency: '',
    is_reversal: '',
    demo_mode: 'ALL',
    date_from: '',
    date_to: '',
    ordering: '-transaction_date',
  });

  const { data, isLoading, isError, error, refetch, isFetching } = useAdminTransactions(params);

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
      transaction_type: '',
      category: '',
      currency: '',
      is_reversal: '',
      demo_mode: 'ALL',
      date_from: '',
      date_to: '',
      ordering: '-transaction_date',
    });
  };

  const transactions = data?.results || [];
  const totalCount = data?.count || 0;
  const currentPage = params.page || 1;
  const pageSize = params.page_size || 20;
  const totalPages = Math.max(Math.ceil(totalCount / pageSize), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">Global Transactions Ledger</h2>
          <p className="text-sm text-theme-text-muted">
            Audit buys, sells, cash flows, fees, taxes, and reversals across all portfolios and holdings.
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
              aria-label="Search transactions"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by investment, portfolio, customer email/name, or transaction notes..."
              className="w-full rounded-lg border border-theme-border bg-theme-card pl-9 pr-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
            />
          </div>
          <Button type="submit" variant="primary" size="sm">
            Search
          </Button>
        </form>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by transaction type"
            value={params.transaction_type || ''}
            onChange={(e) =>
              setParams((prev) => ({ ...prev, transaction_type: e.target.value, page: 1 }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Type: All</option>
            {ADMIN_TRANSACTION_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>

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
            aria-label="Filter by reversal status"
            value={params.is_reversal || ''}
            onChange={(e) =>
              setParams((prev) => ({
                ...prev,
                is_reversal: e.target.value as '' | 'true' | 'false',
                page: 1,
              }))
            }
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="">Reversals: All</option>
            <option value="true">Reversals Only</option>
            <option value="false">Exclude Reversals</option>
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
              aria-label="Transaction date from"
              value={params.date_from || ''}
              onChange={(e) => setParams((prev) => ({ ...prev, date_from: e.target.value, page: 1 }))}
              className="rounded-lg border border-theme-border bg-theme-card px-2 py-1 text-xs text-theme-text"
            />
          </label>

          <label className="flex items-center gap-1.5 text-xs text-theme-text-muted">
            <span>To</span>
            <input
              type="date"
              aria-label="Transaction date to"
              value={params.date_to || ''}
              onChange={(e) => setParams((prev) => ({ ...prev, date_to: e.target.value, page: 1 }))}
              className="rounded-lg border border-theme-border bg-theme-card px-2 py-1 text-xs text-theme-text"
            />
          </label>

          <select
            aria-label="Sort transactions"
            value={params.ordering || '-transaction_date'}
            onChange={(e) => setParams((prev) => ({ ...prev, ordering: e.target.value, page: 1 }))}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            <option value="-transaction_date">Date (Newest)</option>
            <option value="transaction_date">Date (Oldest)</option>
            <option value="-amount">Amount (High to Low)</option>
            <option value="amount">Amount (Low to High)</option>
            <option value="-net_cash_flow">Net Cash Flow (High to Low)</option>
            <option value="-created_at">Recorded (Newest)</option>
          </select>

          {(params.search ||
            params.transaction_type ||
            params.category ||
            params.currency ||
            params.is_reversal ||
            params.demo_mode !== 'ALL' ||
            params.date_from ||
            params.date_to) && (
            <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
              Reset
            </Button>
          )}
        </div>
      </div>

      {isLoading && <LoadingState message="Loading transaction ledger..." />}

      {isError && (
        <ErrorState
          title="Unable to Load Transactions"
          message={
            error instanceof ApiClientError
              ? error.message
              : 'An error occurred while retrieving global transactions.'
          }
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !isError && transactions.length === 0 && (
        <EmptyState
          title="No Matching Transactions"
          description="No transactions matched your active filters."
          icon={<ArrowLeftRight className="h-8 w-8 text-theme-text-muted" />}
        />
      )}

      {!isLoading && !isError && transactions.length > 0 && (
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-surface">
            <table className="min-w-full divide-y divide-theme-border text-sm">
              <thead className="bg-theme-card/70 text-xs uppercase text-theme-text-muted">
                <tr>
                  <th className="px-4 py-3 text-left font-semibold">Date</th>
                  <th className="px-4 py-3 text-left font-semibold">Type</th>
                  <th className="px-4 py-3 text-left font-semibold">Investment</th>
                  <th className="px-4 py-3 text-left font-semibold">Owner / Portfolio</th>
                  <th className="px-4 py-3 text-right font-semibold">Units / Price</th>
                  <th className="px-4 py-3 text-right font-semibold">Amount / Net Cash Flow</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-theme-border">
                {transactions.map((tx) => (
                  <tr key={tx.id} className="hover:bg-theme-card/40 transition-colors">
                    <td className="px-4 py-3 text-xs">
                      <div className="font-semibold text-theme-text">
                        {tx.transaction_date || '—'}
                      </div>
                      <div className="text-[11px] text-theme-text-muted">
                        {formatExactTimestamp(tx.created_at)}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
                          tx.reversal_of_id || tx.transaction_type === 'REVERSAL'
                            ? 'bg-rose-500/10 text-rose-500'
                            : tx.transaction_type === 'SELL' || tx.transaction_type === 'WITHDRAWAL'
                              ? 'bg-amber-500/10 text-amber-500'
                              : 'bg-emerald-500/10 text-emerald-500'
                        }`}
                      >
                        {tx.reversal_of_id && <RotateCcw className="h-3 w-3" />}
                        {tx.transaction_type}
                      </span>
                      {tx.reversal_reason && (
                        <div className="mt-1 text-[11px] text-theme-text-muted">
                          {tx.reversal_reason}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <Link
                        to={`/admin-panel/investments/${tx.investment.id}`}
                        className="font-semibold text-theme-primary hover:underline"
                      >
                        {tx.investment.display_name}
                      </Link>
                      <div className="text-theme-text-muted">
                        {tx.investment.category} ({tx.investment.asset_type})
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <Link
                        to={`/admin-panel/users/${tx.owner.id}`}
                        className="font-medium text-theme-text hover:text-theme-primary hover:underline"
                      >
                        {tx.owner.full_name || tx.owner.email}
                      </Link>
                      <div>
                        <Link
                          to={`/admin-panel/portfolios/${tx.portfolio.id}`}
                          className="text-theme-text-muted hover:text-theme-primary hover:underline"
                        >
                          {tx.portfolio.name}
                        </Link>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-xs text-theme-text-muted">
                      <div>{tx.units !== null ? `${tx.units} units` : '—'}</div>
                      {tx.price_per_unit !== null && (
                        <div>@ {formatCurrencyAmount(tx.price_per_unit, tx.currency)}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-xs">
                      <div className="font-semibold text-theme-text">
                        {formatCurrencyAmount(tx.amount, tx.currency)}
                      </div>
                      {tx.net_cash_flow !== null && (
                        <div className="text-theme-text-muted">
                          Net: {formatCurrencyAmount(tx.net_cash_flow, tx.currency)}
                        </div>
                      )}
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
            itemLabel="transactions"
            hasPrevious={Boolean(data?.previous)}
            hasNext={Boolean(data?.next)}
            onPageChange={(nextPage) => setParams((prev) => ({ ...prev, page: nextPage }))}
          />
        </div>
      )}
    </div>
  );
};
