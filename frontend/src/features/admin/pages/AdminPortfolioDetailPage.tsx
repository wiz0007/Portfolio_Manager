import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Archive, ArrowLeft, EyeOff, RotateCcw } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { Button } from '@/shared/ui/Button';
import { AdminActionConfirmationModal } from '../components/AdminActionConfirmationModal';
import {
  useAdminPortfolioDetail,
  useAdminPortfolioInvestments,
  useArchiveAdminPortfolio,
  useRestoreAdminPortfolio,
} from '../hooks/useAdminPortfolios';
import { formatExactTimestamp } from '../utils/formatActivity';

const CATEGORY_OPTIONS = [
  { value: '', label: 'Category: All' },
  { value: 'cash', label: 'Cash' },
  { value: 'fixed_income', label: 'Fixed Income' },
  { value: 'equity', label: 'Equity' },
  { value: 'mutual_funds', label: 'Mutual Funds' },
  { value: 'gold', label: 'Gold' },
  { value: 'real_estate', label: 'Real Estate' },
  { value: 'crypto', label: 'Crypto' },
];

export const AdminPortfolioDetailPage: React.FC = () => {
  const { portfolioId = '' } = useParams<{ portfolioId: string }>();
  const navigate = useNavigate();

  const [invCategory, setInvCategory] = useState('');
  const [invPage, setInvPage] = useState(1);
  const [confirmMode, setConfirmMode] = useState<'archive' | 'restore' | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [mutationMessage, setMutationMessage] = useState<string | null>(null);

  useEffect(() => {
    setInvCategory('');
    setInvPage(1);
    setConfirmMode(null);
    setMutationError(null);
    setMutationMessage(null);
  }, [portfolioId]);

  const detailQuery = useAdminPortfolioDetail(portfolioId);
  const investmentsQuery = useAdminPortfolioInvestments(
    portfolioId,
    { page: invPage, page_size: 20, category: invCategory },
    detailQuery.isSuccess
  );

  const archiveMutation = useArchiveAdminPortfolio(portfolioId);
  const restoreMutation = useRestoreAdminPortfolio(portfolioId);

  if (detailQuery.isLoading) {
    return <LoadingState message="Loading portfolio details and financial summary..." />;
  }

  if (detailQuery.isError) {
    return (
      <ErrorState
        title="Unable to Load Portfolio Details"
        message={
          detailQuery.error instanceof ApiClientError
            ? detailQuery.error.message
            : 'Could not retrieve administrative portfolio record.'
        }
        onRetry={() => detailQuery.refetch()}
      />
    );
  }

  const portfolio = detailQuery.data;
  if (!portfolio) {
    return null;
  }

  const summary = portfolio.financial_summary;
  const investments = investmentsQuery.data?.results || [];
  const totalInvCount = investmentsQuery.data?.count || 0;
  const totalInvPages = Math.max(Math.ceil(totalInvCount / 20), 1);

  const handleConfirmAction = async ({ reason }: { reason: string }) => {
    setMutationError(null);
    setMutationMessage(null);
    try {
      const res =
        confirmMode === 'archive'
          ? await archiveMutation.mutateAsync({ reason })
          : await restoreMutation.mutateAsync({ reason });
      setConfirmMode(null);
      setMutationMessage(res.message);
    } catch (err) {
      setMutationError(
        err instanceof ApiClientError ? err.message : 'Unable to update portfolio archival state.'
      );
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/admin-panel/portfolios"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-theme-text-muted hover:text-theme-text"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Portfolios
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-2xl font-bold text-theme-text">{portfolio.name}</h2>
            <span
              className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                portfolio.is_archived
                  ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
                  : 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
              }`}
            >
              {portfolio.is_archived ? 'Archived' : 'Active'}
            </span>
          </div>
          <p className="text-xs font-mono text-theme-text-muted">ID: {portfolio.id}</p>
        </div>

        <Button
          type="button"
          variant={portfolio.is_archived ? 'primary' : 'danger'}
          size="sm"
          onClick={() => {
            setMutationError(null);
            setConfirmMode(portfolio.is_archived ? 'restore' : 'archive');
          }}
        >
          {portfolio.is_archived ? (
            <>
              <RotateCcw className="h-4 w-4 mr-1.5" />
              Restore Portfolio
            </>
          ) : (
            <>
              <Archive className="h-4 w-4 mr-1.5" />
              Archive Portfolio
            </>
          )}
        </Button>
      </div>

      {mutationMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-500"
        >
          {mutationMessage}
        </div>
      )}

      {/* Portfolio Metadata & Owner */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-theme-text">Portfolio Information</h3>
          <p className="text-sm text-theme-text-secondary">
            {portfolio.description || 'No portfolio description provided.'}
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-2 text-xs">
            <div>
              <div className="text-theme-text-muted">Base Currency</div>
              <div className="font-semibold text-theme-text">{portfolio.base_currency}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Created</div>
              <div className="font-semibold text-theme-text">{formatExactTimestamp(portfolio.created_at)}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Last Updated</div>
              <div className="font-semibold text-theme-text">{formatExactTimestamp(portfolio.updated_at)}</div>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-2">
          <h3 className="text-sm font-semibold text-theme-text">Owner</h3>
          <div className="font-medium text-theme-text">{portfolio.owner.full_name || 'Unnamed User'}</div>
          <div className="text-xs text-theme-text-muted">{portfolio.owner.email}</div>
          <div className="flex items-center gap-2 pt-1">
            <span
              className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                portfolio.owner.is_active
                  ? 'bg-emerald-500/10 text-emerald-500'
                  : 'bg-rose-500/10 text-rose-500'
              }`}
            >
              {portfolio.owner.is_active ? 'Account Active' : 'Account Inactive'}
            </span>
          </div>
          {portfolio.owner.id && (
            <div className="pt-2">
              <Link
                to={`/admin-panel/users/${portfolio.owner.id}`}
                className="text-xs font-medium text-theme-primary hover:underline"
              >
                Inspect User Profile
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Financial Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-theme-border bg-theme-card p-4">
          <div className="text-xs text-theme-text-muted">Combined Recorded Valuation</div>
          <div className="mt-1 text-lg font-bold text-theme-text tabular-nums">
            {summary.valuation_currency}{' '}
            {summary.combined_recorded_valuation || summary.total_current_valuation}
          </div>
          <div className="text-[11px] text-theme-text-muted">Status: {summary.valuation_status}</div>
        </div>
        <div className="rounded-xl border border-theme-border bg-theme-card p-4">
          <div className="text-xs text-theme-text-muted">Active Current Valuation</div>
          <div className="mt-1 text-lg font-bold text-theme-text tabular-nums">
            {summary.valuation_currency} {summary.active_current_valuation || summary.active_valuation}
          </div>
          <div className="text-[11px] text-theme-text-muted">{summary.active_investments} active holdings</div>
        </div>
        <div className="rounded-xl border border-theme-border bg-theme-card p-4">
          <div className="text-xs text-theme-text-muted">Closed Last Recorded Value</div>
          <div className="mt-1 text-lg font-bold text-theme-text tabular-nums">
            {summary.valuation_currency} {summary.closed_last_recorded_valuation || summary.closed_valuation}
          </div>
          <div className="text-[11px] text-theme-text-muted">{summary.closed_investments} closed holdings</div>
        </div>
        <div className="rounded-xl border border-theme-border bg-theme-card p-4">
          <div className="text-xs text-theme-text-muted">Investment Visibility</div>
          <div className="mt-1 text-lg font-bold text-theme-text tabular-nums">
            {summary.total_investments} Total
          </div>
          <div className="text-[11px] text-theme-text-muted">
            {summary.visible_investments} visible / {summary.hidden_investments} hidden
          </div>
        </div>
      </div>

      {summary.unconverted_currency_totals.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 space-y-2">
          <div className="text-sm font-semibold text-amber-500">
            Unconverted Foreign Holdings ({summary.unconverted_holdings_count})
          </div>
          <p className="text-xs text-theme-text-secondary">
            FX rates to {summary.valuation_currency} were unavailable for these currencies, so original amounts are displayed separately:
          </p>
          <div className="flex flex-wrap gap-3">
            {summary.unconverted_currency_totals.map((item) => (
              <div key={item.currency} className="rounded-lg border border-amber-500/20 bg-theme-card px-3 py-2 text-xs">
                <span className="font-semibold text-theme-text">{item.currency}</span>: {item.total_amount} (
                {item.holdings_count} holdings)
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Category Allocation */}
      <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
        <h3 className="text-sm font-semibold text-theme-text">Category Allocation</h3>
        {portfolio.category_allocation.length === 0 ? (
          <p className="text-xs text-theme-text-muted">No converted active category allocations available.</p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {portfolio.category_allocation.map((alloc) => (
              <div
                key={alloc.category}
                className="flex items-center justify-between rounded-lg border border-theme-border bg-theme-surface/50 px-3 py-2 text-xs"
              >
                <div>
                  <div className="font-medium text-theme-text">{alloc.label}</div>
                  <div className="text-theme-text-muted">
                    {summary.valuation_currency} {alloc.market_value}
                  </div>
                </div>
                <span className="font-semibold text-theme-primary">{alloc.percentage}%</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Associated Investments */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <h3 className="text-base font-bold text-theme-text">Associated Investments</h3>
          <select
            aria-label="Filter portfolio investments by category"
            value={invCategory}
            onChange={(e) => {
              setInvCategory(e.target.value);
              setInvPage(1);
            }}
            className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
          >
            {CATEGORY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {investmentsQuery.isLoading && <LoadingState message="Loading portfolio investments..." />}
        {investmentsQuery.isError && (
          <ErrorState
            title="Unable to Load Portfolio Investments"
            message="Failed to retrieve investments for this portfolio."
            onRetry={() => investmentsQuery.refetch()}
          />
        )}
        {!investmentsQuery.isLoading && !investmentsQuery.isError && investments.length === 0 && (
          <EmptyState
            title="No Investments Found"
            description="This portfolio currently has no investments matching the selected filter."
          />
        )}
        {!investmentsQuery.isLoading && !investmentsQuery.isError && investments.length > 0 && (
          <div className="space-y-3">
            <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-card">
              <table className="min-w-full divide-y divide-theme-border text-sm">
                <thead className="bg-theme-surface/70 text-xs font-semibold uppercase tracking-wider text-theme-text-muted">
                  <tr>
                    <th className="px-4 py-3 text-left">Investment</th>
                    <th className="px-4 py-3 text-left">Category / Type</th>
                    <th className="px-4 py-3 text-right">Current Value</th>
                    <th className="px-4 py-3 text-left">Acquisition Date</th>
                    <th className="px-4 py-3 text-left">Valuation Method</th>
                    <th className="px-4 py-3 text-left">Lifecycle / Visibility</th>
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
                      className="hover:bg-theme-surface/40 cursor-pointer focus:outline-none focus:bg-theme-surface/60"
                    >
                      <td className="px-4 py-3 font-medium text-theme-text">{inv.display_name}</td>
                      <td className="px-4 py-3 text-xs text-theme-text-secondary">
                        <div>{inv.category}</div>
                        <div className="text-theme-text-muted">{inv.asset_type}</div>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums font-semibold text-theme-text">
                        {inv.currency} {inv.current_value ?? '—'}
                      </td>
                      <td className="px-4 py-3 text-xs text-theme-text-muted">
                        {inv.acquisition_date || '—'}
                      </td>
                      <td className="px-4 py-3 text-xs text-theme-text-muted">{inv.valuation_method}</td>
                      <td className="px-4 py-3 text-xs">
                        <div className="flex flex-wrap gap-1.5">
                          <span
                            className={`rounded-full px-2 py-0.5 font-medium ${
                              inv.is_active
                                ? 'bg-emerald-500/10 text-emerald-500'
                                : 'bg-slate-500/10 text-theme-text-muted'
                            }`}
                          >
                            {inv.is_active ? 'Active' : 'Closed'}
                          </span>
                          {!inv.is_visible && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/10 text-amber-500 px-2 py-0.5 font-medium">
                              <EyeOff className="h-3 w-3" /> Hidden
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                        <Link
                          to={`/admin-panel/investments/${inv.id}`}
                          className="text-xs font-medium text-theme-primary hover:underline"
                        >
                          Details
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {totalInvPages > 1 && (
              <div className="flex items-center justify-between text-xs text-theme-text-muted">
                <span>
                  Page {invPage} of {totalInvPages} ({totalInvCount} investments)
                </span>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={invPage <= 1}
                    onClick={() => setInvPage((p) => Math.max(p - 1, 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={invPage >= totalInvPages}
                    onClick={() => setInvPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {confirmMode && (
        <AdminActionConfirmationModal
          title={confirmMode === 'archive' ? 'Archive Portfolio' : 'Restore Portfolio'}
          subtitle={portfolio.name}
          description={
            confirmMode === 'archive'
              ? 'Archiving freezes customer-facing modifications on this portfolio and excludes it from default active summaries while preserving all investments, transactions, and valuations.'
              : 'Restoring makes this portfolio active again in customer-facing views while keeping all preserved holdings and historical records intact.'
          }
          confirmLabel={confirmMode === 'archive' ? 'Confirm Archive' : 'Confirm Restore'}
          tone={confirmMode === 'archive' ? 'danger' : 'primary'}
          isSubmitting={archiveMutation.isPending || restoreMutation.isPending}
          errorMessage={mutationError}
          onCancel={() => setConfirmMode(null)}
          onConfirm={handleConfirmAction}
        />
      )}
    </div>
  );
};
