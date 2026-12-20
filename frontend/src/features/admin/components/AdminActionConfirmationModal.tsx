import React, { useEffect, useState } from 'react';
import { AlertTriangle, X } from 'lucide-react';
import { Button } from '@/shared/ui/Button';

export interface AdminActionConfirmationModalProps {
  title: string;
  subtitle: string;
  description: string;
  confirmLabel: string;
  tone?: 'primary' | 'danger';
  requireClosedDate?: boolean;
  defaultClosedDate?: string;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onCancel: () => void;
  onConfirm: (payload: { reason: string; closed_date?: string }) => void;
}

export const AdminActionConfirmationModal: React.FC<AdminActionConfirmationModalProps> = ({
  title,
  subtitle,
  description,
  confirmLabel,
  tone = 'danger',
  requireClosedDate = false,
  defaultClosedDate = '',
  isSubmitting,
  errorMessage,
  onCancel,
  onConfirm,
}) => {
  const [reason, setReason] = useState('');
  const [closedDate, setClosedDate] = useState(
    defaultClosedDate || new Date().toISOString().slice(0, 10)
  );
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !isSubmitting) {
        onCancel();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isSubmitting, onCancel]);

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
    if (requireClosedDate && !closedDate.trim()) {
      setLocalError('Please select a valid closure date.');
      return;
    }
    setLocalError(null);
    onConfirm(
      requireClosedDate ? { reason: trimmed, closed_date: closedDate.trim() } : { reason: trimmed }
    );
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="admin-action-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-theme-bg/80 backdrop-blur-sm p-4"
    >
      <div className="max-w-md w-full rounded-2xl border border-theme-border bg-theme-card p-6 shadow-xl">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                tone === 'primary' ? 'bg-theme-primary/10 text-theme-primary' : 'bg-rose-500/10 text-rose-500'
              }`}
            >
              <AlertTriangle className="h-5 w-5" />
            </div>
            <div>
              <h2 id="admin-action-modal-title" className="text-lg font-bold text-theme-text">
                {title}
              </h2>
              <p className="text-xs text-theme-text-muted">{subtitle}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Close action dialog"
            className="text-theme-text-muted hover:text-theme-text"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-4 text-sm text-theme-text-secondary">{description}</p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          {requireClosedDate && (
            <div>
              <label
                htmlFor="admin-action-closed-date"
                className="block text-xs font-medium text-theme-text mb-1.5"
              >
                Closure Date (Required)
              </label>
              <input
                id="admin-action-closed-date"
                type="date"
                value={closedDate}
                onChange={(e) => setClosedDate(e.target.value)}
                className="w-full rounded-lg border border-theme-border bg-theme-surface px-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
              />
            </div>
          )}

          <div>
            <label
              htmlFor="admin-action-reason-input"
              className="block text-xs font-medium text-theme-text mb-1.5"
            >
              Administrative Reason (Required)
            </label>
            <textarea
              id="admin-action-reason-input"
              rows={3}
              maxLength={500}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Provide a clear audit reason..."
              className="w-full rounded-lg border border-theme-border bg-theme-surface px-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
            />
          </div>

          {(localError || errorMessage) && (
            <div
              role="alert"
              className="rounded-lg bg-rose-500/10 border border-rose-500/20 px-3 py-2 text-xs text-rose-500"
            >
              {localError || errorMessage}
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="secondary" onClick={onCancel} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant={tone === 'primary' ? 'primary' : 'danger'}
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Processing...' : confirmLabel}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
