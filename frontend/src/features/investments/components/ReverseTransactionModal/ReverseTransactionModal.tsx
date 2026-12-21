import React, { useRef, useState } from 'react';
import { X, AlertTriangle, RotateCcw } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { investmentApi } from '../../api/investmentApi';
import { invalidateDashboardQueries } from '@/features/dashboard/hooks/useDashboard';
import { getApiErrorData } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { useDialogA11y } from '@/shared/hooks/useDialogA11y';

export interface ReverseTransactionModalProps {
  portfolioId: string;
  investmentId: string;
  transaction: {
    id: string;
    transaction_type: string;
    transaction_date: string;
    units?: number | string;
    amount: number | string;
    currency?: string;
  };
  onClose: () => void;
  onSuccess: () => void;
}

export const ReverseTransactionModal: React.FC<ReverseTransactionModalProps> = ({
  portfolioId,
  investmentId,
  transaction,
  onClose,
  onSuccess,
}) => {
  const queryClient = useQueryClient();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  useDialogA11y({ isOpen: true, onClose, containerRef: dialogRef });
  const [reason, setReason] = useState<string>('User initiated compensating reversal');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string>(() => crypto.randomUUID());

  const mutation = useMutation({
    mutationFn: async () => {
      if (!reason.trim()) {
        throw new Error('Reversal reason is required.');
      }
      return investmentApi.reverseTransaction(investmentId, transaction.id, reason.trim(), idempotencyKey);
    },
    onSuccess: () => {
      setIdempotencyKey(crypto.randomUUID());
      queryClient.invalidateQueries({ queryKey: ['investment', portfolioId, investmentId] });
      invalidateDashboardQueries(queryClient);
      queryClient.invalidateQueries({ queryKey: ['investments'] });
      queryClient.invalidateQueries({ queryKey: ['analytics'] });
      onSuccess();
    },
    onError: (err: unknown) => {
      const data = getApiErrorData<{ detail?: string }>(err);
      const msg =
        data?.detail ||
        (err instanceof Error ? err.message : undefined) ||
        'Failed to execute transaction reversal.';
      setErrorMsg(msg);
    },
  });

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !mutation.isPending) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 overflow-y-auto"
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="reverse-tx-title"
        className="relative w-full max-w-md max-h-[90dvh] overflow-y-auto bg-theme-surface border border-theme-border rounded-2xl shadow-2xl my-8 focus:outline-none"
      >
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-theme-border bg-theme-card/40">
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/20">
              <RotateCcw className="h-4 w-4" />
            </div>
            <div>
              <h2 id="reverse-tx-title" className="text-base font-bold text-theme-text">
                Reverse Transaction
              </h2>
              <p className="text-xs text-theme-text-muted">
                Create an immutable compensating reversal
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close dialog"
            className="p-1.5 rounded-lg text-theme-text-muted hover:text-theme-text hover:bg-theme-hover transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">
              {errorMsg}
            </div>
          )}

          <div className="p-4 rounded-xl bg-theme-card/60 border border-theme-border text-xs space-y-2">
            <div className="flex justify-between">
              <span className="text-theme-text-muted">Transaction Type:</span>
              <span className="font-semibold text-theme-text">{transaction.transaction_type}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-theme-text-muted">Date:</span>
              <span className="font-semibold text-theme-text">{transaction.transaction_date}</span>
            </div>
            {Number(transaction.units) > 0 && (
              <div className="flex justify-between">
                <span className="text-theme-text-muted">Quantity:</span>
                <span className="font-semibold text-theme-text">{transaction.units} units</span>
              </div>
            )}
            <div className="flex justify-between">
              <span className="text-theme-text-muted">Amount:</span>
              <span className="font-semibold text-theme-text">
                {transaction.currency || 'INR'} {Number(transaction.amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </span>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400 text-xs flex gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <div>
              Reversals create an auditable compensating transaction that inverts units, cost basis, and cash flows. The original record remains preserved in the ledger.
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
              Reason for Reversal *
            </label>
            <textarea
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
              placeholder="e.g. Inadvertent duplicate entry, correction of quantity"
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-4 border-t border-theme-border bg-theme-card/40">
          <Button variant="outline" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button
            variant="danger"
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="flex items-center gap-1.5"
          >
            <RotateCcw className="h-4 w-4" />
            <span>{mutation.isPending ? 'Reversing...' : 'Execute Reversal'}</span>
          </Button>
        </div>
      </div>
    </div>
  );
};
