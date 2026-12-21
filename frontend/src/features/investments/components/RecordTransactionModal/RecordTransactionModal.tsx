import React, { useRef, useState } from 'react';
import { X, ShieldCheck } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { investmentApi } from '../../api/investmentApi';
import { invalidateDashboardQueries } from '@/features/dashboard/hooks/useDashboard';
import { getApiErrorData } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { useDialogA11y } from '@/shared/hooks/useDialogA11y';

export interface RecordTransactionModalProps {
  portfolioId: string;
  investmentId: string;
  investmentName: string;
  currency?: string;
  availableUnits?: number | string;
  onClose: () => void;
  onSuccess: () => void;
}

const getTodayDate = (): string => {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

export const RecordTransactionModal: React.FC<RecordTransactionModalProps> = ({
  portfolioId,
  investmentId,
  investmentName,
  currency = 'INR',
  availableUnits,
  onClose,
  onSuccess,
}) => {
  const queryClient = useQueryClient();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  useDialogA11y({ isOpen: true, onClose, containerRef: dialogRef });

  const [transactionType, setTransactionType] = useState<string>('BUY');
  const [transactionDate, setTransactionDate] = useState<string>(getTodayDate());
  const [units, setUnits] = useState<string>('1');
  const [pricePerUnit, setPricePerUnit] = useState<string>('0');
  const [amount, setAmount] = useState<string>('0');
  const [fees, setFees] = useState<string>('0');
  const [taxes, setTaxes] = useState<string>('0');
  const [notes, setNotes] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string>(() => crypto.randomUUID());

  const handleUnitsChange = (val: string) => {
    setUnits(val);
    const u = parseFloat(val);
    const p = parseFloat(pricePerUnit);
    if (!isNaN(u) && !isNaN(p) && u > 0 && p > 0) {
      setAmount((u * p).toFixed(2));
    }
  };

  const handlePriceChange = (val: string) => {
    setPricePerUnit(val);
    const u = parseFloat(units);
    const p = parseFloat(val);
    if (!isNaN(u) && !isNaN(p) && u > 0 && p > 0) {
      setAmount((u * p).toFixed(2));
    }
  };

  const mutation = useMutation({
    mutationFn: async () => {
      const u = parseFloat(units) || 0;
      const p = parseFloat(pricePerUnit) || 0;
      const a = parseFloat(amount) || (u * p);
      const f = parseFloat(fees) || 0;
      const t = parseFloat(taxes) || 0;

      return investmentApi.recordTransaction(
        investmentId,
        {
          transaction_type: transactionType,
          transaction_date: transactionDate,
          units: u,
          price_per_unit: p,
          amount: a,
          gross_amount: a,
          fees: f,
          taxes: t,
          notes: notes.trim(),
        },
        idempotencyKey
      );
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
      const data = getApiErrorData<{
        units?: string[];
        amount?: string[];
        transaction_type?: string[];
        detail?: string;
      }>(err);
      const msg =
        data?.units?.[0] ||
        data?.amount?.[0] ||
        data?.transaction_type?.[0] ||
        data?.detail ||
        (err instanceof Error ? err.message : undefined) ||
        'Failed to record transaction.';
      setErrorMsg(msg);
    },
  });

  const isQuantityApplicable = ['BUY', 'SELL'].includes(transactionType);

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
        aria-labelledby="record-tx-title"
        className="relative w-full max-w-lg max-h-[90dvh] overflow-y-auto bg-theme-surface border border-theme-border rounded-2xl shadow-2xl my-8 focus:outline-none"
      >
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-theme-border bg-theme-card/40">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-theme-primary">
              Ledger Transaction Entry
            </div>
            <h2 id="record-tx-title" className="text-lg font-bold text-theme-text mt-0.5">
              Record Transaction for {investmentName}
            </h2>
          </div>
          <button
            onClick={onClose}
            aria-label="Close dialog"
            className="p-1.5 rounded-lg text-theme-text-muted hover:text-theme-text hover:bg-theme-hover transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Form Body */}
        <div className="p-6 space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs">
              {errorMsg}
            </div>
          )}

          {/* Transaction Type Select */}
          <div>
            <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
              Transaction Type
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5">
              {['BUY', 'SELL', 'DIVIDEND', 'INTEREST', 'FEE'].map((type) => (
                <button
                  key={type}
                  type="button"
                  onClick={() => setTransactionType(type)}
                  className={`py-2 px-1 text-xs font-bold rounded-lg border transition-colors ${
                    transactionType === type
                      ? 'bg-theme-primary text-theme-primary-foreground border-theme-primary shadow-sm'
                      : 'bg-theme-card/40 border-theme-border text-theme-text-muted hover:text-theme-text hover:bg-theme-hover'
                  }`}
                >
                  {type}
                </button>
              ))}
            </div>
          </div>

          {/* Date */}
          <div>
            <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
              Transaction Date
            </label>
            <input
              type="date"
              value={transactionDate}
              onChange={(e) => setTransactionDate(e.target.value)}
              className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2.5 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
            />
          </div>

          {/* Units and Price per Unit (For BUY / SELL) */}
          {isQuantityApplicable && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
                  Quantity / Units
                  {transactionType === 'SELL' && availableUnits !== undefined && (
                    <span className="text-[10px] text-theme-text-muted lowercase ml-1">
                      (max {availableUnits})
                    </span>
                  )}
                </label>
                <input
                  type="number"
                  step="any"
                  min="0.0001"
                  value={units}
                  onChange={(e) => handleUnitsChange(e.target.value)}
                  className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2.5 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
                  placeholder="Units"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
                  Price per Unit ({currency})
                </label>
                <input
                  type="number"
                  step="any"
                  min="0"
                  value={pricePerUnit}
                  onChange={(e) => handlePriceChange(e.target.value)}
                  className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2.5 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
                  placeholder="Price"
                />
              </div>
            </div>
          )}

          {/* Gross Consideration / Amount */}
          <div>
            <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
              Gross Amount ({currency})
            </label>
            <input
              type="number"
              step="any"
              min="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2.5 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
              placeholder="Total Consideration Amount"
            />
          </div>

          {/* Fees & Taxes */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
                Brokerage / Fees ({currency})
              </label>
              <input
                type="number"
                step="any"
                min="0"
                value={fees}
                onChange={(e) => setFees(e.target.value)}
                className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2.5 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
                placeholder="0.00"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
                Taxes / STT ({currency})
              </label>
              <input
                type="number"
                step="any"
                min="0"
                value={taxes}
                onChange={(e) => setTaxes(e.target.value)}
                className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2.5 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
                placeholder="0.00"
              />
            </div>
          </div>

          {/* Notes */}
          <div>
            <label className="block text-xs font-semibold text-theme-text-muted uppercase tracking-wider mb-1.5">
              Transaction Notes
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full text-xs rounded-xl border border-theme-border bg-theme-card/50 text-theme-text px-3 py-2 font-medium focus:outline-none focus:ring-1 focus:ring-theme-primary"
              placeholder="e.g. SIP installment, quarterly dividend, rebalancing disposal"
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-4 border-t border-theme-border bg-theme-card/40">
          <Button variant="outline" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="flex items-center gap-1.5"
          >
            <ShieldCheck className="h-4 w-4" />
            <span>{mutation.isPending ? 'Committing...' : 'Commit Transaction'}</span>
          </Button>
        </div>
      </div>
    </div>
  );
};
