import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import {
  Briefcase,
  Plus,
  Trash2,
  Edit2,
  ArrowRight,
  Search,
  Calendar,
  AlertTriangle,
  Loader2,
} from 'lucide-react';
import { usePortfolios, useDeletePortfolio } from '../hooks/usePortfolios';
import { Portfolio } from '../types';
import { Dialog } from '@/design-system';
import { Button } from '@/shared/ui/Button';
import { Input } from '@/shared/ui/Input';
import styles from './PortfoliosPage.module.css';

export const PortfoliosPage: React.FC = () => {
  const navigate = useNavigate();
  const { data: portfolios = [], isLoading, isError } = usePortfolios();
  const { mutate: deletePortfolio, isPending: isDeleting } = useDeletePortfolio();

  const [searchQuery, setSearchQuery] = useState('');
  const [deletingPortfolio, setDeletingPortfolio] = useState<Portfolio | null>(null);
  const [deleteError, setDeleteError] = useState('');

  const filteredPortfolios = portfolios.filter(
    (p) =>
      p.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      p.base_currency.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (p.description && p.description.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  const confirmDelete = () => {
    if (!deletingPortfolio) return;
    setDeleteError('');
    deletePortfolio(deletingPortfolio.id, {
      onSuccess: () => {
        setDeletingPortfolio(null);
      },
      onError: (err: unknown) => {
        const message = err instanceof Error ? err.message : undefined;
        setDeleteError(message || 'Failed to delete portfolio. Please try again.');
      },
    });
  };

  const formatDate = (dateStr: string) => {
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

  return (
    <div className={styles.page}>
      {/* Compact Command Bar (navbar already renders "Portfolios") */}
      <div className={styles.commandBar}>
        <div className={styles.searchCluster}>
          {portfolios.length > 0 && (
            <div className={styles.searchWrap}>
              <Search className={styles.searchIcon} aria-hidden="true" />
              <Input
                type="text"
                placeholder="Filter portfolios..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-9 bg-[var(--color-surface-card)] border-[var(--color-border-subtle)] text-[var(--color-text-primary)] text-xs h-9"
              />
            </div>
          )}
          {!isLoading && !isError && (
            <span className={styles.countBadge}>
              {filteredPortfolios.length} {filteredPortfolios.length === 1 ? 'portfolio' : 'portfolios'}
            </span>
          )}
        </div>

        <Button
          size="sm"
          leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
          onClick={() => navigate('/portfolios/new')}
        >
          Portfolio
        </Button>
      </div>

      {/* Loading state */}
      {isLoading && (
        <div className="py-12 flex flex-col items-center justify-center text-[var(--color-text-muted)]">
          <Loader2 className="h-6 w-6 animate-spin text-[var(--color-brand-primary)] mb-2" />
          <p className="text-xs">Loading portfolios...</p>
        </div>
      )}

      {/* Error state */}
      {isError && (
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-5 text-center text-rose-300">
          <AlertTriangle className="h-6 w-6 text-rose-400 mx-auto mb-1.5" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-rose-200">Unable to load portfolios</h2>
          <p className="text-xs text-rose-400/80 mt-1">
            A network error occurred while loading portfolios.
          </p>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && !isError && portfolios.length === 0 && (
        <div className={styles.emptyPanel}>
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[var(--color-brand-primary-subtle)] text-[var(--color-brand-primary)]">
            <Briefcase className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">No Portfolios Found</h2>
          <p className="max-w-sm text-xs text-[var(--color-text-muted)]">
            Create your first portfolio to organize holdings and currencies.
          </p>
          <Button
            size="sm"
            leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
            onClick={() => navigate('/portfolios/new')}
            className="mt-1"
          >
            Create Your First Portfolio
          </Button>
        </div>
      )}

      {/* Content-Fitted Portfolio Grid (clicking card opens portfolio) */}
      {!isLoading && !isError && portfolios.length > 0 && (
        <>
          {filteredPortfolios.length === 0 ? (
            <div className="text-center py-10 text-[var(--color-text-muted)] text-xs">
              No portfolios match "{searchQuery}".
            </div>
          ) : (
            <div className={styles.portfolioGrid}>
              {filteredPortfolios.map((portfolio) => (
                <article
                  key={portfolio.id}
                  onClick={() => navigate(`/portfolios/${portfolio.id}`)}
                  className={styles.portfolioCard}
                >
                  <div className={styles.cardTop}>
                    <div className="min-w-0 flex-1">
                      <Link
                        to={`/portfolios/${portfolio.id}`}
                        onClick={(e) => e.stopPropagation()}
                        className={styles.cardTitleLink}
                        title={portfolio.name}
                      >
                        {portfolio.name}
                      </Link>
                    </div>
                    <span className={styles.currencyBadge}>{portfolio.base_currency}</span>
                  </div>

                  {portfolio.description && (
                    <p className={styles.cardDesc}>{portfolio.description}</p>
                  )}

                  <div className={styles.cardMetaRow}>
                    <span className={styles.cardDate}>
                      <Calendar className="h-3 w-3" aria-hidden="true" />
                      <span>{formatDate(portfolio.created_at)}</span>
                    </span>

                    <div className={styles.cardActions}>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/portfolios/${portfolio.id}`);
                        }}
                        className={styles.iconActionBtn}
                        title={`Open ${portfolio.name}`}
                        aria-label={`Open ${portfolio.name}`}
                      >
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/portfolios/${portfolio.id}/edit`);
                        }}
                        className={styles.iconActionBtn}
                        title="Edit portfolio"
                        aria-label={`Edit ${portfolio.name}`}
                      >
                        <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setDeletingPortfolio(portfolio);
                        }}
                        className={`${styles.iconActionBtn} ${styles.iconActionDanger}`}
                        title="Delete portfolio"
                        aria-label={`Delete ${portfolio.name}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}

      {/* Delete Confirmation Dialog */}
      <Dialog
        isOpen={Boolean(deletingPortfolio)}
        onClose={() => {
          if (!isDeleting) setDeletingPortfolio(null);
        }}
        title="Delete Portfolio"
        maxWidth="sm"
        footer={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setDeletingPortfolio(null)}
              disabled={isDeleting}
              className="text-theme-text border-theme-border hover:bg-theme-hover"
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              onClick={confirmDelete}
              isLoading={isDeleting}
            >
              Delete
            </Button>
          </>
        }
      >
        {deletingPortfolio && (
          <div className="space-y-3">
            <div className="flex items-start gap-3">
              <div className="h-9 w-9 rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20 flex items-center justify-center shrink-0">
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
              </div>
              <p className="text-xs text-theme-text-muted leading-relaxed m-0">
                Are you sure you want to delete{' '}
                <span className="font-semibold text-theme-text">"{deletingPortfolio.name}"</span>?
                This action cannot be undone.
              </p>
            </div>
            {deleteError && (
              <div className="p-3 rounded-lg bg-rose-950/20 border border-rose-900/30 text-rose-300 text-xs">
                {deleteError}
              </div>
            )}
          </div>
        )}
      </Dialog>
    </div>
  );
};
