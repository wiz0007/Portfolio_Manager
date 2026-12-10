import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Eye, EyeOff, Lock, Unlock } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { ErrorState, LoadingState } from '@/design-system';
import { Button } from '@/shared/ui/Button';
import { AdminActionConfirmationModal } from '../components/AdminActionConfirmationModal';
import {
  useAdminInvestmentDetail,
  useAdminInvestmentTransactions,
  useAdminInvestmentValuations,
  useCloseAdminInvestment,
  useHideAdminInvestment,
  useReopenAdminInvestment,
  useRestoreAdminInvestmentVisibility,
} from '../hooks/useAdminInvestments';
import { formatExactTimestamp } from '../utils/formatActivity';

type ActionMode = 'close' | 'reopen' | 'hide' | 'restore_visibility' | null;

export const AdminInvestmentDetailPage: React.FC = () => {
  const { investmentId = '' } = useParams<{ investmentId: string }>();
  const [historyTab, setHistoryTab] = useState<'transactions' | 'valuations'>('transactions');
  const [txPage, setTxPage] = useState(1);
  const [valPage, setValPage] = useState(1);
  const [actionMode, setActionMode] = useState<ActionMode>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  useEffect(() => {
    setHistoryTab('transactions');
    setTxPage(1);
    setValPage(1);
    setActionMode(null);
    setActionError(null);
    setActionSuccess(null);
  }, [investmentId]);

  const detailQuery = useAdminInvestmentDetail(investmentId);
  const txPaginationNeeded = Boolean(detailQuery.data?.has_more_transactions || txPage > 1);
  const valPaginationNeeded = Boolean(detailQuery.data?.has_more_valuations || valPage > 1);

  const txHistoryQuery = useAdminInvestmentTransactions(
    investmentId,
    txPage,
    20,
    detailQuery.isSuccess && historyTab === 'transactions' && txPaginationNeeded
  );
  const valHistoryQuery = useAdminInvestmentValuations(
    investmentId,
    valPage,
    20,
    detailQuery.isSuccess && historyTab === 'valuations' && valPaginationNeeded
  );
  const closeMutation = useCloseAdminInvestment(investmentId);
  const reopenMutation = useReopenAdminInvestment(investmentId);
  const hideMutation = useHideAdminInvestment(investmentId);
  const restoreVisMutation = useRestoreAdminInvestmentVisibility(investmentId);

  if (detailQuery.isLoading) {
    return <LoadingState message="Loading investment details and audit history..." />;
  }

  if (detailQuery.isError) {
    return (
      <ErrorState
        title="Unable to Load Investment"
        message={
          detailQuery.error instanceof ApiClientError
            ? detailQuery.error.message
            : 'Could not retrieve administrative investment details.'
        }
        onRetry={() => detailQuery.refetch()}
      />
    );
  }

  const inv = detailQuery.data;
  if (!inv) {
    return null;
  }

  const isMutating =
    closeMutation.isPending ||
    reopenMutation.isPending ||
    hideMutation.isPending ||
    restoreVisMutation.isPending;

  const handleConfirm = async ({ reason, closed_date }: { reason: string; closed_date?: string }) => {
    setActionError(null);
    setActionSuccess(null);
    try {
      let res;
      if (actionMode === 'close') {
        res = await closeMutation.mutateAsync({ closed_date: closed_date || '', reason });
      } else if (actionMode === 'reopen') {
        res = await reopenMutation.mutateAsync({ reason });
      } else if (actionMode === 'hide') {
        res = await hideMutation.mutateAsync({ reason });
      } else if (actionMode === 'restore_visibility') {
        res = await restoreVisMutation.mutateAsync({ reason });
      }
      setActionMode(null);
      if (res) {
        setActionSuccess(res.message);
      }
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : 'Unable to complete operation.');
    }
  };

  const detailEntries = Object.entries(inv.asset_details || {});

  const modalConfig =
    actionMode === 'close'
      ? {
          title: 'Close Investment',
          confirmLabel: 'Confirm Closure',
          tone: 'danger' as const,
          requireClosedDate: true,
          description:
            'Closing marks this holding as inactive while preserving ownership, transactions, and historical valuations.',
        }
      : actionMode === 'reopen'
        ? {
            title: 'Reopen Investment',
            confirmLabel: 'Confirm Reopen',
            tone: 'primary' as const,
            requireClosedDate: false,
            description:
              'Reopening restores active lifecycle status and clears the current closure fields while retaining historical audit logs.',
          }
        : actionMode === 'hide'
          ? {
              title: 'Hide Investment from Customer',
              confirmLabel: 'Confirm Hide',
              tone: 'danger' as const,
              requireClosedDate: false,
              description:
                'Hiding removes this investment from customer-facing lists and dashboard summaries without altering lifecycle status or financial history.',
            }
          : {
              title: 'Restore Customer Visibility',
              confirmLabel: 'Confirm Restore Visibility',
              tone: 'primary' as const,
              requireClosedDate: false,
              description:
                'Restoring visibility makes this investment visible to the customer again without reopening or changing lifecycle state.',
            };

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/admin-panel/investments"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-theme-text-muted hover:text-theme-text"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Investments
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-2xl font-bold text-theme-text">{inv.display_name}</h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                inv.is_active
                  ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
                  : 'bg-slate-500/10 text-theme-text-muted border border-theme-border'
              }`}
            >
              {inv.is_active ? 'Active' : 'Closed'}
            </span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                inv.is_visible
                  ? 'bg-theme-surface text-theme-text-muted border border-theme-border'
                  : 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
              }`}
            >
              {!inv.is_visible && <EyeOff className="h-3 w-3" />}
              {inv.is_visible ? 'Customer Visible' : 'Hidden from Customer'}
            </span>
          </div>
          <p className="text-xs font-mono text-theme-text-muted">ID: {inv.id}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant={inv.is_active ? 'danger' : 'primary'}
            size="sm"
            onClick={() => {
              setActionError(null);
              setActionMode(inv.is_active ? 'close' : 'reopen');
            }}
          >
            {inv.is_active ? (
              <>
                <Lock className="h-4 w-4 mr-1.5" />
                Close Investment
              </>
            ) : (
              <>
                <Unlock className="h-4 w-4 mr-1.5" />
                Reopen Investment
              </>
            )}
          </Button>

          <Button
            type="button"
            variant={inv.is_visible ? 'secondary' : 'primary'}
            size="sm"
            onClick={() => {
              setActionError(null);
              setActionMode(inv.is_visible ? 'hide' : 'restore_visibility');
            }}
          >
            {inv.is_visible ? (
              <>
                <EyeOff className="h-4 w-4 mr-1.5" />
                Hide from Customer
              </>
            ) : (
              <>
                <Eye className="h-4 w-4 mr-1.5" />
                Restore Visibility
              </>
            )}
          </Button>
        </div>
      </div>

      {actionSuccess && (
        <div
          role="status"
          className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-500"
        >
          {actionSuccess}
        </div>
      )}

      {/* 1. General Information & 2. Financial Information */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-theme-text">General Information</h3>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <div className="text-theme-text-muted">Owner</div>
              <div className="font-medium text-theme-text">
                {inv.owner.id ? (
                  <Link to={`/admin-panel/users/${inv.owner.id}`} className="text-theme-primary hover:underline">
                    {inv.owner.full_name || inv.owner.email}
                  </Link>
                ) : (
                  inv.owner.email
                )}
              </div>
              <div className="text-theme-text-muted">{inv.owner.email}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Portfolio</div>
              <Link
                to={`/admin-panel/portfolios/${inv.portfolio.id}`}
                className="font-medium text-theme-primary hover:underline"
              >
                {inv.portfolio.name}
              </Link>
              {inv.portfolio.is_archived && <div className="text-amber-500">Portfolio Archived</div>}
            </div>
            <div>
              <div className="text-theme-text-muted">Category</div>
              <div className="font-medium text-theme-text">{inv.category}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Asset Type</div>
              <div className="font-medium text-theme-text">{inv.asset_type}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Created</div>
              <div className="font-medium text-theme-text">{formatExactTimestamp(inv.created_at)}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Updated</div>
              <div className="font-medium text-theme-text">{formatExactTimestamp(inv.updated_at)}</div>
            </div>
          </div>
          {inv.notes && (
            <div className="pt-2 border-t border-theme-border text-xs">
              <div className="text-theme-text-muted mb-1">Notes</div>
              <div className="text-theme-text-secondary whitespace-pre-wrap">{inv.notes}</div>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-theme-text">Financial & Lifecycle Information</h3>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <div className="text-theme-text-muted">Initial Value</div>
              <div className="font-semibold text-theme-text tabular-nums">
                {inv.currency} {inv.initial_value ?? '—'}
              </div>
            </div>
            <div>
              <div className="text-theme-text-muted">Current Value</div>
              <div className="font-semibold text-theme-text tabular-nums">
                {inv.currency} {inv.current_value ?? '—'}
              </div>
            </div>
            <div>
              <div className="text-theme-text-muted">Valuation Method</div>
              <div className="font-medium text-theme-text">{inv.valuation_method}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Latest Valuation</div>
              <div className="font-medium text-theme-text">
                {inv.latest_valuation ? `${inv.latest_valuation.valuation_date} (${inv.latest_valuation.source})` : 'None'}
              </div>
            </div>
            <div>
              <div className="text-theme-text-muted">Acquisition / Opening Date</div>
              <div className="font-semibold text-theme-text">{inv.acquisition_date || '—'}</div>
            </div>
            <div>
              <div className="text-theme-text-muted">Customer Visibility</div>
              <div className="font-medium text-theme-text">
                {inv.is_visible ? 'Visible' : 'Hidden from Customer'}
              </div>
            </div>
            {!inv.is_active && (
              <>
                <div>
                  <div className="text-theme-text-muted">Closure Date</div>
                  <div className="font-semibold text-theme-text">{inv.closed_date || '—'}</div>
                </div>
                <div>
                  <div className="text-theme-text-muted">Closure Reason</div>
                  <div className="font-medium text-theme-text">{inv.closure_reason || '—'}</div>
                </div>
              </>
            )}
          </div>
          {inv.instrument_summary && (
            <div className="pt-2 border-t border-theme-border text-xs">
              <span className="text-theme-text-muted">Instrument: </span>
              <span className="font-medium text-theme-text">{inv.instrument_summary}</span>
            </div>
          )}
        </div>
      </div>

      {/* Asset-Specific Details */}
      <div className="rounded-xl border border-theme-border bg-theme-card p-5 space-y-3">
        <h3 className="text-sm font-semibold text-theme-text">Asset-Specific Details (Masked Read-Only)</h3>
        {detailEntries.length === 0 ? (
          <p className="text-xs text-theme-text-muted">No category-specific detail record attached.</p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
            {detailEntries.map(([key, val]) => (
              <div key={key} className="rounded-lg border border-theme-border bg-theme-surface/40 px-3 py-2">
                <div className="text-theme-text-muted capitalize">{key.replace(/_/g, ' ')}</div>
                <div className="font-medium text-theme-text break-all">
                  {val === null || val === undefined || val === '' ? '—' : String(val)}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Read-Only History Tabs */}
      <div className="rounded-xl border border-theme-border bg-theme-card overflow-hidden">
        <div className="flex border-b border-theme-border bg-theme-surface/50 px-4">
          <button
            type="button"
            onClick={() => setHistoryTab('transactions')}
            className={`px-4 py-3 text-xs font-semibold border-b-2 transition-colors ${
              historyTab === 'transactions'
                ? 'border-theme-primary text-theme-primary'
                : 'border-transparent text-theme-text-muted hover:text-theme-text'
            }`}
          >
            Transactions ({inv.transaction_count})
          </button>
          <button
            type="button"
            onClick={() => setHistoryTab('valuations')}
            className={`px-4 py-3 text-xs font-semibold border-b-2 transition-colors ${
              historyTab === 'valuations'
                ? 'border-theme-primary text-theme-primary'
                : 'border-transparent text-theme-text-muted hover:text-theme-text'
            }`}
          >
            Valuation History ({inv.valuation_count})
          </button>
        </div>

        <div className="p-4">
          {historyTab === 'transactions' ? (
            txPaginationNeeded && txHistoryQuery.isLoading ? (
              <p className="text-xs text-theme-text-muted">Loading paginated transactions...</p>
            ) : txPaginationNeeded && txHistoryQuery.isError ? (
              <div className="text-xs text-rose-500 flex items-center justify-between">
                <span>Unable to load paginated transactions.</span>
                <Button type="button" size="sm" variant="secondary" onClick={() => txHistoryQuery.refetch()}>
                  Retry
                </Button>
              </div>
            ) : (() => {
              const displayedTransactions =
                txPaginationNeeded && txHistoryQuery.data
                  ? txHistoryQuery.data.results
                  : inv.transactions;
              const txTotal = txPaginationNeeded && txHistoryQuery.data ? txHistoryQuery.data.count : inv.transaction_count;
              const txTotalPages = Math.max(Math.ceil(txTotal / 20), 1);

              if (displayedTransactions.length === 0) {
                return <p className="text-xs text-theme-text-muted">No historical transactions recorded.</p>;
              }

              return (
                <div className="space-y-3">
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-theme-border text-xs">
                      <thead className="text-theme-text-muted uppercase">
                        <tr>
                          <th className="py-2 pr-4 text-left">Date</th>
                          <th className="py-2 pr-4 text-left">Type</th>
                          <th className="py-2 pr-4 text-right">Units</th>
                          <th className="py-2 pr-4 text-right">Gross / Amount</th>
                          <th className="py-2 pr-4 text-right">Fees / Taxes</th>
                          <th className="py-2 pr-4 text-right">Net Cash Flow</th>
                          <th className="py-2 text-left">Notes / Reversal</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-theme-border">
                        {displayedTransactions.map((tx) => (
                          <tr key={tx.id}>
                            <td className="py-2 pr-4 text-theme-text-muted">{tx.transaction_date || '—'}</td>
                            <td className="py-2 pr-4 font-medium text-theme-text">{tx.transaction_type}</td>
                            <td className="py-2 pr-4 text-right tabular-nums text-theme-text">{tx.units ?? '—'}</td>
                            <td className="py-2 pr-4 text-right tabular-nums font-semibold text-theme-text">
                              <div>{tx.currency} {tx.amount}</div>
                              {tx.gross_amount ? (
                                <div className="text-[11px] font-normal text-theme-text-muted">
                                  Gross: {tx.currency} {tx.gross_amount}
                                </div>
                              ) : null}
                            </td>
                            <td className="py-2 pr-4 text-right tabular-nums text-theme-text-muted">
                              Fees: {tx.fees || '0.00'} · Tax: {tx.taxes || '0.00'}
                            </td>
                            <td className="py-2 pr-4 text-right tabular-nums text-theme-text">
                              {tx.net_cash_flow ? `${tx.currency} ${tx.net_cash_flow}` : '—'}
                            </td>
                            <td className="py-2 text-theme-text-muted">
                              <div>{tx.notes || '—'}</div>
                              {tx.reversal_of_id ? (
                                <div className="text-[11px] text-amber-500">
                                  Reversal of {tx.reversal_of_id}
                                  {tx.reversal_reason ? ` (${tx.reversal_reason})` : ''}
                                </div>
                              ) : null}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {txPaginationNeeded && (
                    <div className="flex items-center justify-between text-xs text-theme-text-muted pt-2 border-t border-theme-border">
                      <span>
                        Transactions page {txPage} of {txTotalPages} ({txTotal} total)
                      </span>
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          disabled={!txHistoryQuery.data?.previous || txPage <= 1}
                          onClick={() => setTxPage((p) => Math.max(p - 1, 1))}
                        >
                          Previous
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          disabled={!txHistoryQuery.data?.next || txPage >= txTotalPages}
                          onClick={() => setTxPage((p) => p + 1)}
                        >
                          Next
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })()
          ) : valPaginationNeeded && valHistoryQuery.isLoading ? (
            <p className="text-xs text-theme-text-muted">Loading paginated valuations...</p>
          ) : valPaginationNeeded && valHistoryQuery.isError ? (
            <div className="text-xs text-rose-500 flex items-center justify-between">
              <span>Unable to load paginated valuations.</span>
              <Button type="button" size="sm" variant="secondary" onClick={() => valHistoryQuery.refetch()}>
                Retry
              </Button>
            </div>
          ) : (() => {
            const displayedValuations =
              valPaginationNeeded && valHistoryQuery.data
                ? valHistoryQuery.data.results
                : inv.valuations;
            const valTotal = valPaginationNeeded && valHistoryQuery.data ? valHistoryQuery.data.count : inv.valuation_count;
            const valTotalPages = Math.max(Math.ceil(valTotal / 20), 1);

            if (displayedValuations.length === 0) {
              return <p className="text-xs text-theme-text-muted">No historical valuations recorded.</p>;
            }

            return (
              <div className="space-y-3">
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-theme-border text-xs">
                    <thead className="text-theme-text-muted uppercase">
                      <tr>
                        <th className="py-2 pr-4 text-left">Valuation Date</th>
                        <th className="py-2 pr-4 text-right">Amount</th>
                        <th className="py-2 pr-4 text-left">Method</th>
                        <th className="py-2 pr-4 text-left">Source / Reference</th>
                        <th className="py-2 pr-4 text-left">Observed At</th>
                        <th className="py-2 text-left">Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-theme-border">
                      {displayedValuations.map((val) => (
                        <tr key={val.id}>
                          <td className="py-2 pr-4 text-theme-text-muted">{val.valuation_date || '—'}</td>
                          <td className="py-2 pr-4 text-right tabular-nums font-semibold text-theme-text">
                            {val.currency} {val.amount}
                          </td>
                          <td className="py-2 pr-4 text-theme-text">{val.valuation_method}</td>
                          <td className="py-2 pr-4 text-theme-text-muted">
                            <div>{val.source}</div>
                            {val.source_reference ? (
                              <div className="text-[11px] text-theme-text-muted/80">{val.source_reference}</div>
                            ) : null}
                          </td>
                          <td className="py-2 pr-4 text-theme-text-muted">
                            {val.observed_at ? formatExactTimestamp(val.observed_at) : '—'}
                          </td>
                          <td className="py-2 text-theme-text-muted">{val.notes || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {valPaginationNeeded && (
                  <div className="flex items-center justify-between text-xs text-theme-text-muted pt-2 border-t border-theme-border">
                    <span>
                      Valuations page {valPage} of {valTotalPages} ({valTotal} total)
                    </span>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        disabled={!valHistoryQuery.data?.previous || valPage <= 1}
                        onClick={() => setValPage((p) => Math.max(p - 1, 1))}
                      >
                        Previous
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        disabled={!valHistoryQuery.data?.next || valPage >= valTotalPages}
                        onClick={() => setValPage((p) => p + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            );
          })()}
        </div>
      </div>

      {actionMode && (
        <AdminActionConfirmationModal
          title={modalConfig.title}
          subtitle={inv.display_name}
          description={modalConfig.description}
          confirmLabel={modalConfig.confirmLabel}
          tone={modalConfig.tone}
          requireClosedDate={modalConfig.requireClosedDate}
          isSubmitting={isMutating}
          errorMessage={actionError}
          onCancel={() => setActionMode(null)}
          onConfirm={handleConfirm}
        />
      )}
    </div>
  );
};
