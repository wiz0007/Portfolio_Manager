import React, { useEffect, useState, useMemo, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Layers,
  Plus,
  Eye,
  Edit2,
  Trash2,
  TrendingUp,
  AlertCircle,
} from 'lucide-react';
import { InvestmentListItem } from '../../types/investmentApiTypes';
import { useDeleteInvestment, useArchiveInvestment } from '../../hooks/useInvestments';
import { usePortfolioPerformance } from '@/features/analytics/api/analyticsApi';
import { InvestmentDetailModal } from '../InvestmentDetailModal/InvestmentDetailModal';
import { InvestmentEditModal } from '../InvestmentEditModal/InvestmentEditModal';
import { Button } from '@/shared/ui/Button';
<<<<<<< Updated upstream
=======
import { getApiErrorData } from '@/services/api/client';
import { useDialogA11y } from '@/shared/hooks/useDialogA11y';
>>>>>>> Stashed changes
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';

export interface HoldingsListProps {
  portfolioId: string;
  baseCurrency: string;
  investments: InvestmentListItem[];
  isLoading?: boolean;
  initialDetailId?: string | null;
  onClearInitialDetail?: () => void;
}

const CATEGORY_FILTERS = [
  { id: 'all', label: 'All Assets' },
  { id: 'cash', label: 'Cash & Bank' },
  { id: 'fixed_income', label: 'Fixed Income' },
  { id: 'equity', label: 'Equities' },
  { id: 'mutual_funds', label: 'Mutual Funds' },
  { id: 'gold', label: 'Gold' },
  { id: 'real_estate', label: 'Real Estate' },
  { id: 'crypto', label: 'Crypto' },
];

export const HoldingsList: React.FC<HoldingsListProps> = ({
  portfolioId,
  baseCurrency,
  investments,
  isLoading = false,
  initialDetailId = null,
  onClearInitialDetail,
}) => {
  const navigate = useNavigate();
  const deleteMutation = useDeleteInvestment(portfolioId);
  const archiveMutation = useArchiveInvestment(portfolioId);
  const { data: portfolioPerf } = usePortfolioPerformance(portfolioId);

  const [selectedCategory, setSelectedCategory] = useState('all');
  const [detailInvestmentId, setDetailInvestmentId] = useState<string | null>(initialDetailId);
  const [editInvestmentId, setEditInvestmentId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<InvestmentListItem | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const deleteDialogRef = useRef<HTMLDivElement | null>(null);

  useDialogA11y({
    isOpen: Boolean(deleteTarget),
    onClose: () => {
      if (!deleteMutation.isPending && !archiveMutation.isPending) {
        setDeleteTarget(null);
        setDeleteError(null);
      }
    },
    containerRef: deleteDialogRef,
  });

  useEffect(() => {
    if (initialDetailId) {
      setDetailInvestmentId(initialDetailId);
    }
  }, [initialDetailId]);

  // Filtered investments
  const filteredInvestments = useMemo(() => {
    if (selectedCategory === 'all') return investments;
    return investments.filter((inv) => inv.category === selectedCategory);
  }, [investments, selectedCategory]);

  // Aggregate stats: Use canonical portfolio performance when available for all-holdings view
  const { totalInitial, totalCurrent, netGain, netGainPct } = useMemo(() => {
    if (selectedCategory === 'all' && portfolioPerf) {
      const initial = parseFloat(portfolioPerf.total_invested_capital || '0');
      const current = parseFloat(portfolioPerf.current_value || '0');
      const gain = parseFloat(portfolioPerf.total_pnl || portfolioPerf.unrealized_pnl || '0');
      const pct = initial > 0 ? (gain / initial) * 100 : 0;
      return {
        totalInitial: initial,
        totalCurrent: current,
        netGain: gain,
        netGainPct: pct,
      };
    }
    let initialSum = 0;
    let currentSum = 0;
    filteredInvestments.forEach((inv) => {
      initialSum += Number(inv.initial_value || 0);
      currentSum += Number(inv.current_value || 0);
    });
    const gain = currentSum - initialSum;
    const pct = initialSum > 0 ? (gain / initialSum) * 100 : 0;
    return {
      totalInitial: initialSum,
      totalCurrent: currentSum,
      netGain: gain,
      netGainPct: pct,
    };
  }, [selectedCategory, portfolioPerf, filteredInvestments]);

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    try {
      setDeleteError(null);
      await deleteMutation.mutateAsync(deleteTarget.id);
      setDeleteTarget(null);
    } catch (err: unknown) {
      const resp =
        typeof err === 'object' && err !== null && 'response' in err
          ? (err as { response?: { data?: { can_archive?: boolean; error?: string; detail?: string } } }).response?.data
          : undefined;
      if (resp?.can_archive || resp?.error === 'PROTECTED_FINANCIAL_HISTORY') {
        setDeleteError(resp.detail || 'Cannot delete holding with transaction history. You can archive it instead.');
      } else {
        setDeleteError('Failed to delete investment holding. It may contain protected financial history.');
      }
    }
  };

  const handleArchiveConfirm = async () => {
    if (!deleteTarget) return;
    try {
      setDeleteError(null);
      await archiveMutation.mutateAsync(deleteTarget.id);
      setDeleteTarget(null);
    } catch (err) {
      console.error('Failed to archive investment holding:', err);
      setDeleteError('Failed to archive investment holding.');
    }
  };

  if (isLoading) {
    return (
      <div className="p-12 text-center text-sm text-theme-text-muted">
        Loading portfolio holdings...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Unified Content-Fitted KPI Strip */}
      <div className={sectionStyles.kpiStrip}>
        <div className={`${sectionStyles.kpiSegment} ${sectionStyles.kpiSegmentPrimary}`}>
          <div className={sectionStyles.kpiLabel}>Current Valuation</div>
          <div className={sectionStyles.kpiValueRow}>
            <span className={sectionStyles.kpiCurrency}>{baseCurrency}</span>
            <span className={sectionStyles.kpiValuePrimary}>
              {totalCurrent.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>
          <div className={sectionStyles.kpiFooter}>
            <span>
              {investments.length} {investments.length === 1 ? 'holding' : 'holdings'}
            </span>
          </div>
        </div>

        <div className={sectionStyles.kpiSegment}>
          <div className={sectionStyles.kpiLabel}>Capital Invested</div>
          <div className={sectionStyles.kpiValueRow}>
            <span className={sectionStyles.kpiCurrency}>{baseCurrency}</span>
            <span className={sectionStyles.kpiValue}>
              {totalInitial.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>
          <div className={sectionStyles.kpiFooter}>
            <span>
              {new Set(investments.map((i) => i.category)).size} asset{' '}
              {new Set(investments.map((i) => i.category)).size === 1 ? 'category' : 'categories'}
            </span>
          </div>
        </div>

        <div className={sectionStyles.kpiSegment}>
          <div className={sectionStyles.kpiLabel}>Net Return (P&amp;L)</div>
          <div className={sectionStyles.kpiValueRow}>
            <span className={sectionStyles.kpiCurrency}>{baseCurrency}</span>
            <span
              className={`${sectionStyles.kpiValue} ${
                netGain >= 0 ? sectionStyles.kpiValuePositive : sectionStyles.kpiValueNegative
              }`.trim()}
            >
              {netGain >= 0 ? '+' : '-'}
              {Math.abs(netGain).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
            <span
              className={`${sectionStyles.kpiTrendBadge} ${
                netGain >= 0 ? sectionStyles.kpiTrendPositive : sectionStyles.kpiTrendNegative
              }`.trim()}
            >
              {netGain >= 0 ? '+' : ''}
              {netGainPct.toFixed(2)}%
            </span>
          </div>
          <div className={sectionStyles.kpiFooter}>
            <span>Absolute return</span>
          </div>
        </div>
      </div>

      {/* Category Filter Rail (single primary CTA lives in Portfolio header) */}
      <div className={sectionStyles.filterRail} role="group" aria-label="Filter holdings by category">
        {CATEGORY_FILTERS.map((cat) => {
          const count =
            cat.id === 'all'
              ? investments.length
              : investments.filter((i) => i.category === cat.id).length;
          const isSelected = selectedCategory === cat.id;

          return (
            <button
              key={cat.id}
              type="button"
              onClick={() => setSelectedCategory(cat.id)}
              className={`${sectionStyles.filterChip} ${
                isSelected ? sectionStyles.filterChipActive : ''
              } inline-flex items-center gap-1.5`.trim()}
            >
              <span>{cat.label}</span>
              {count > 0 && (
                <span className="text-[10px] opacity-80 font-semibold">{count}</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Holdings List / Empty State */}
      {filteredInvestments.length === 0 ? (
        <div className={`${sectionStyles.panel} ${sectionStyles.stateCompact}`}>
          <Layers className="h-6 w-6 text-[var(--color-text-muted)] opacity-60" aria-hidden="true" />
          <span className={sectionStyles.stateTitle}>No Holdings Found</span>
          <p className={sectionStyles.stateDesc}>
            {investments.length === 0
              ? 'This portfolio has no recorded investments yet. Add bank deposits, equities, real estate, gold, bonds, or crypto.'
              : `No investments match "${selectedCategory}".`}
          </p>
          <Button
            onClick={() => navigate(`/investments/new?portfolioId=${portfolioId}`)}
            size="sm"
            leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
            className="mt-1"
          >
            Investment
          </Button>
        </div>
      ) : (
        <div className="border border-[var(--color-border-subtle)] rounded-xl bg-[var(--color-surface-card)] overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[var(--color-bg-subtle)] border-b border-[var(--color-border-subtle)] text-[11px] uppercase tracking-wider text-[var(--color-text-muted)] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Asset / Holding</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5 text-right">Cost Outlay</th>
                  <th className="px-4 py-2.5 text-right">Current Value</th>
                  <th className="px-4 py-2.5 text-right">Unrealized P&amp;L</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border-subtle)]">
                {filteredInvestments.map((inv) => {
                  const initial = Number(inv.initial_value || 0);
                  const current = Number(inv.current_value || 0);
                  const diff = current - initial;
                  const diffPct = initial > 0 ? (diff / initial) * 100 : 0;

                  return (
                    <tr
                      key={inv.id}
                      className="hover:bg-[var(--color-surface-hover)] transition-colors group"
                    >
                      <td className="px-4 py-3">
                        {inv.instrument ? (
                          <Link
                            to={`/markets?instrument=${inv.instrument}`}
                            title="Open chart in Markets"
                            className="inline-flex items-center gap-1.5 font-semibold text-[var(--color-text-primary)] hover:text-[var(--color-brand-primary)] transition-colors"
                          >
                            <span>{inv.display_name}</span>
                            <TrendingUp className="h-3 w-3 opacity-60 group-hover:opacity-100" aria-hidden="true" />
                          </Link>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setDetailInvestmentId(inv.id)}
                            title="View holding details"
                            className="font-semibold text-[var(--color-text-primary)] hover:text-[var(--color-brand-primary)] transition-colors text-left"
                          >
                            {inv.display_name}
                          </button>
                        )}
                        <div className="text-[11px] text-[var(--color-text-muted)] capitalize">
                          {inv.asset_type.replace(/_/g, ' ')}
                        </div>
                      </td>

                      <td className="px-4 py-3">
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold bg-[var(--color-brand-primary-subtle)] text-[var(--color-brand-primary)] uppercase tracking-wide">
                          {inv.category.replace(/_/g, ' ')}
                        </span>
                      </td>

                      <td className="px-4 py-3 text-right font-mono text-xs text-[var(--color-text-secondary)] tabular-nums">
                        {inv.currency} {initial.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>

                      <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-[var(--color-text-primary)] tabular-nums">
                        {inv.currency} {current.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>

                      <td className="px-4 py-3 text-right tabular-nums">
                        <div
                          className={`font-mono text-xs font-semibold ${
                            diff >= 0 ? 'text-[var(--color-positive-text)]' : 'text-[var(--color-negative-text)]'
                          }`}
                        >
                          {diff >= 0 ? '+' : ''}
                          {inv.currency} {diff.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                        </div>
                        <div className="text-[10px] text-[var(--color-text-muted)] font-mono">
                          {diffPct >= 0 ? '+' : ''}
                          {diffPct.toFixed(2)}%
                        </div>
                      </td>

                      <td className="px-4 py-3 text-right">
                        <div className="flex items-center justify-end gap-1">
                          <button
                            type="button"
                            onClick={() => setDetailInvestmentId(inv.id)}
                            title="View holding specifications"
                            className="p-1.5 rounded-lg text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-surface-active)] transition-colors"
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditInvestmentId(inv.id)}
                            title="Edit holding"
                            className="p-1.5 rounded-lg text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-surface-active)] transition-colors"
                          >
                            <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(inv)}
                            title="Delete holding"
                            className="p-1.5 rounded-lg text-[var(--color-text-muted)] hover:text-[var(--color-negative-text)] hover:bg-[var(--color-negative-subtle)] transition-colors"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Detail Modal */}
      {detailInvestmentId && (
        <InvestmentDetailModal
          portfolioId={portfolioId}
          investmentId={detailInvestmentId}
          onClose={() => {
            setDetailInvestmentId(null);
            onClearInitialDetail?.();
          }}
          onEdit={() => {
            const id = detailInvestmentId;
            setDetailInvestmentId(null);
            onClearInitialDetail?.();
            setEditInvestmentId(id);
          }}
        />
      )}

      {/* Edit Modal */}
      {editInvestmentId && (
        <InvestmentEditModal
          portfolioId={portfolioId}
          investmentId={editInvestmentId}
          onClose={() => setEditInvestmentId(null)}
        />
      )}

      {/* Delete Confirmation Dialog */}
      {deleteTarget && (
        <div
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget && !deleteMutation.isPending && !archiveMutation.isPending) {
              setDeleteTarget(null);
              setDeleteError(null);
            }
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
        >
          <div
            ref={deleteDialogRef}
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-holding-title"
            className="relative w-full max-w-md max-h-[90dvh] overflow-y-auto bg-theme-surface border border-theme-border rounded-2xl shadow-2xl p-6 space-y-4 focus:outline-none"
          >
            <div className="flex items-center gap-3 text-rose-400">
              <div className="h-10 w-10 rounded-full bg-rose-500/10 border border-rose-500/20 flex items-center justify-center shrink-0">
                <AlertCircle className="h-5 w-5" />
              </div>
              <h3 id="delete-holding-title" className="text-base font-bold text-theme-text">
                Delete Investment Holding?
              </h3>
            </div>
            {deleteError ? (
              <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/20 text-xs text-amber-300 space-y-1">
                <div className="font-semibold">Financial History Protected</div>
                <div>{deleteError}</div>
              </div>
            ) : (
              <p className="text-xs text-theme-text-muted leading-relaxed">
                Are you sure you want to delete{' '}
                <strong className="text-theme-text">{deleteTarget.display_name}</strong>? If this holding contains
                financial transactions or recorded valuations, it cannot be deleted permanently and should be archived.
              </p>
            )}
            <div className="flex items-center justify-end gap-3 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setDeleteTarget(null);
                  setDeleteError(null);
                }}
                disabled={deleteMutation.isPending || archiveMutation.isPending}
              >
                Cancel
              </Button>
              {deleteError ? (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={handleArchiveConfirm}
                  disabled={archiveMutation.isPending}
                >
                  {archiveMutation.isPending ? 'Archiving...' : 'Archive Holding'}
                </Button>
              ) : (
                <Button
                  variant="danger"
                  size="sm"
                  onClick={handleDeleteConfirm}
                  disabled={deleteMutation.isPending}
                >
                  {deleteMutation.isPending ? 'Deleting...' : 'Delete Holding'}
                </Button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
