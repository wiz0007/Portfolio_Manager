import React, { useEffect, useRef } from 'react';
import { Sparkles, X, Lightbulb, Clock, CheckCircle2 } from 'lucide-react';
import { Button } from '@/shared/ui/Button';

export interface AiComingSoonModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  description?: string;
}

export const AiComingSoonModal: React.FC<AiComingSoonModalProps> = ({
  isOpen,
  onClose,
  title = 'AI Explanations Coming Soon',
  description = 'AI-assisted portfolio explanations and analytics commentary are temporarily suspended while we upgrade provider capacity and intelligence models. Normal portfolio management and analytics calculations continue to function without interruption.',
}) => {
  const modalRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  // Close on Escape key press
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        onClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    closeButtonRef.current?.focus();

    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-200"
      onClick={onClose}
      role="presentation"
    >
      <div
        ref={modalRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="ai-coming-soon-title"
        aria-describedby="ai-coming-soon-desc"
        className="relative w-full max-w-lg bg-theme-surface border border-theme-border rounded-2xl shadow-2xl flex flex-col overflow-hidden animate-in zoom-in-95 duration-200"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-5 border-b border-theme-border bg-theme-surface">
          <div className="flex items-center space-x-3">
            <div className="h-10 w-10 rounded-xl bg-purple-500/10 border border-purple-500/20 text-purple-600 dark:text-purple-400 flex items-center justify-center">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 id="ai-coming-soon-title" className="text-base font-semibold text-theme-text">
                  {title}
                </h2>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20">
                  <Clock className="h-3 w-3" />
                  Upcoming
                </span>
              </div>
              <p className="text-xs text-theme-text-muted mt-0.5">
                Financial intelligence enhancements in progress
              </p>
            </div>
          </div>
          <button
            ref={closeButtonRef}
            onClick={onClose}
            aria-label="Close dialog"
            className="p-1.5 rounded-lg text-theme-text-muted hover:text-theme-text hover:bg-theme-hover transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content body */}
        <div className="p-6 space-y-5 text-sm text-theme-text">
          <div className="p-4 rounded-xl bg-purple-500/5 border border-purple-500/10 text-theme-text space-y-2">
            <div className="flex items-start gap-2.5">
              <Lightbulb className="h-4 w-4 text-purple-600 dark:text-purple-400 shrink-0 mt-0.5" />
              <p id="ai-coming-soon-desc" className="text-xs leading-relaxed text-theme-text-muted">
                {description}
              </p>
            </div>
          </div>

          <div>
            <h3 className="text-xs font-semibold text-theme-text uppercase tracking-wider mb-3">
              What to expect when reactivated
            </h3>
            <ul className="space-y-2.5 text-xs text-theme-text-muted">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />
                <span>
                  <strong className="text-theme-text">Plain-Language Analytics:</strong> Context-grounded explanations of portfolio returns, XIRR, CAGR, and cash flows.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />
                <span>
                  <strong className="text-theme-text">Asset Allocation Commentary:</strong> Visual breakdown of equity, crypto, real estate, and cash concentration.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />
                <span>
                  <strong className="text-theme-text">Holding-Level Deep Dives:</strong> Detailed explanation of individual unrealized and realized gain drivers.
                </span>
              </li>
            </ul>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end px-6 py-4 border-t border-theme-border bg-theme-surface/50 gap-3">
          <Button
            variant="primary"
            size="sm"
            onClick={onClose}
            className="bg-purple-600 hover:bg-purple-700 text-white shadow-sm"
          >
            Understood
          </Button>
        </div>
      </div>
    </div>
  );
};
