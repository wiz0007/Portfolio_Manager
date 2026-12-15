import React from 'react';
import { useNavigate, useParams, useSearchParams, Link } from 'react-router-dom';
import {
  ArrowLeft,
  Edit2,
  Plus,
  Calendar,
  Loader2,
  ShieldAlert,
} from 'lucide-react';
import { usePortfolio } from '../hooks/usePortfolios';
import { useInvestments } from '@/features/investments/hooks/useInvestments';
import { HoldingsList } from '@/features/investments/components';
import { Button } from '@/shared/ui/Button';

export const PortfolioDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialHoldingId = searchParams.get('holding');

  const navigate = useNavigate();
  const { data: portfolio, isLoading, isError } = usePortfolio(id || '');
  const { data: investments, isLoading: isLoadingInvestments } = useInvestments(id || '');

  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '';
    try {
      return new Date(dateStr).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      });
    } catch {
      return dateStr;
    }
  };

  const clearHoldingParam = () => {
    if (!searchParams.has('holding')) return;
    const next = new URLSearchParams(searchParams);
    next.delete('holding');
    setSearchParams(next, { replace: true });
  };

  if (isLoading) {
    return (
      <div className="py-16 flex flex-col items-center justify-center text-[var(--color-text-muted)]">
        <Loader2 className="h-6 w-6 animate-spin text-[var(--color-brand-primary)] mb-2" />
        <p className="text-xs">Loading portfolio...</p>
      </div>
    );
  }

  if (isError || !portfolio) {
    return (
      <div className="max-w-md mx-auto text-center py-16 space-y-3">
        <div className="h-11 w-11 rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20 flex items-center justify-center mx-auto">
          <ShieldAlert className="h-5 w-5" />
        </div>
        <h2 className="text-base font-semibold text-[var(--color-text-primary)]">Portfolio Unavailable</h2>
        <p className="text-xs text-[var(--color-text-muted)]">
          This portfolio does not exist or you do not have permission to access it.
        </p>
        <Link to="/portfolios">
          <Button variant="outline" size="sm">
            Back to Portfolios
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4 min-w-0">
      {/* Compact Command Header */}
      <div className="space-y-2 pb-3 border-b border-[var(--color-border-subtle)]">
        <Link
          to="/portfolios"
          className="inline-flex items-center gap-1 text-xs font-medium text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Portfolios</span>
        </Link>

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-bold tracking-tight text-[var(--color-text-primary)] m-0">
                {portfolio.name}
              </h1>
              <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-semibold bg-[var(--color-brand-primary-subtle)] text-[var(--color-brand-primary)] font-mono">
                {portfolio.base_currency}
              </span>
              <span className="inline-flex items-center gap-1 text-[11px] text-[var(--color-text-muted)]">
                <Calendar className="h-3 w-3" aria-hidden="true" />
                <span>Created {formatDate(portfolio.created_at)}</span>
              </span>
            </div>

            {portfolio.description && (
              <p className="text-xs text-[var(--color-text-secondary)] max-w-2xl m-0">
                {portfolio.description}
              </p>
            )}
          </div>

          {/* 1 Primary (+ Investment) + 1 Secondary (Edit) */}
          <div className="flex items-center gap-2 shrink-0">
            <Button
              variant="outline"
              size="sm"
              leftIcon={<Edit2 className="h-3.5 w-3.5" aria-hidden="true" />}
              onClick={() => navigate(`/portfolios/${portfolio.id}/edit`)}
            >
              Edit
            </Button>
            <Button
              size="sm"
              leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
              onClick={() => navigate(`/investments/new?portfolioId=${portfolio.id}`)}
            >
              Investment
            </Button>
          </div>
        </div>
      </div>

      {/* Holdings Summary Strip & Table */}
      <HoldingsList
        portfolioId={portfolio.id}
        baseCurrency={portfolio.base_currency}
        investments={investments || []}
        isLoading={isLoadingInvestments}
        initialDetailId={initialHoldingId}
        onClearInitialDetail={clearHoldingParam}
      />
    </div>
  );
};
