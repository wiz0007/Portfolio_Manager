import React, { useId, useRef, useState } from 'react';
import { AlertTriangle, X } from 'lucide-react';
import { Button } from '@/shared/ui/Button';
import { useDialogA11y } from '@/shared/hooks/useDialogA11y';

interface UserStatusConfirmationProps {
  userEmail: string;
  currentIsActive: boolean;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onCancel: () => void;
  onConfirm: (nextIsActive: boolean, reason: string) => void;
}

export const UserStatusConfirmation: React.FC<UserStatusConfirmationProps> = ({
  userEmail,
  currentIsActive,
  isSubmitting,
  errorMessage,
  onCancel,
  onConfirm,
}) => {
  const [reason, setReason] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const nextIsActive = !currentIsActive;
  const actionLabel = nextIsActive ? 'Activate Account' : 'Deactivate Account';

  useDialogA11y({ isOpen: true, onClose: onCancel, containerRef: dialogRef });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = reason.trim();
    if (!trimmed) {
      setLocalError('Please provide an administrative reason.');
      return;
    }
    if (trimmed.length > 500) {
      setLocalError('Reason cannot exceed 500 characters.');
      return;
    }
    setLocalError(null);
    onConfirm(nextIsActive, trimmed);
  };

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !isSubmitting) onCancel();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-theme-bg/80 backdrop-blur-sm p-4"
    >
      <div
        ref={dialogRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="max-w-md w-full max-h-[90dvh] overflow-y-auto rounded-2xl border border-theme-border bg-theme-card p-6 shadow-xl focus:outline-none"
      >
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                nextIsActive ? 'bg-emerald-500/10 text-emerald-500' : 'bg-rose-500/10 text-rose-500'
              }`}
            >
              <AlertTriangle className="h-5 w-5" />
            </div>
            <div>
              <h2 id={titleId} className="text-lg font-bold text-theme-text">
                {actionLabel}
              </h2>
              <p className="text-xs text-theme-text-muted">{userEmail}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Close confirmation dialog"
            className="text-theme-text-muted hover:text-theme-text"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-4 text-sm text-theme-text-secondary">
          {nextIsActive
            ? 'Restoring this account allows the user to authenticate and access their preserved portfolios and investments.'
            : 'Deactivating this account immediately blocks authentication and invalidates active sessions while preserving all portfolios, holdings, transactions, and valuations.'}
        </p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label htmlFor="status-reason-input" className="block text-xs font-medium text-theme-text mb-1.5">
              Administrative Reason (Required)
            </label>
            <textarea
              id="status-reason-input"
              rows={3}
              maxLength={500}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Explain why this account status is being updated..."
              className="w-full rounded-lg border border-theme-border bg-theme-surface px-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
            />
          </div>

          {(localError || errorMessage) && (
            <div role="alert" className="rounded-lg bg-rose-500/10 border border-rose-500/20 px-3 py-2 text-xs text-rose-500">
              {localError || errorMessage}
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="secondary" onClick={onCancel} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant={nextIsActive ? 'primary' : 'danger'}
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Updating...' : `Confirm ${actionLabel}`}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
