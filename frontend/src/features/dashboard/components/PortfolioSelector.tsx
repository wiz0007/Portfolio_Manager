import React from 'react';
import { ChevronDown } from 'lucide-react';
import { usePortfolios } from '@/features/portfolios/hooks/usePortfolios';

interface PortfolioSelectorProps {
  selectedPortfolioId?: string;
  onSelectPortfolio: (id?: string) => void;
  className?: string;
}

export const PortfolioSelector: React.FC<PortfolioSelectorProps> = ({
  selectedPortfolioId,
  onSelectPortfolio,
  className = '',
}) => {
  const { data: portfolios, isLoading } = usePortfolios();

  if (isLoading || !portfolios || portfolios.length === 0) {
    return null;
  }

  return (
    <div className={`inline-flex items-center gap-2 min-w-0 ${className}`.trim()}>
      <label
        htmlFor="portfolio-scope-select"
        className="text-[11px] font-medium text-[var(--color-text-muted)] shrink-0"
      >
        Scope
      </label>

      <div className="relative inline-block min-w-0">
        <select
          id="portfolio-scope-select"
          value={selectedPortfolioId || 'all'}
          onChange={(e) => {
            const val = e.target.value;
            onSelectPortfolio(val === 'all' ? undefined : val);
          }}
          className="appearance-none rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] py-1 pl-2.5 pr-7 text-xs font-medium text-[var(--color-text-primary)] focus:border-[var(--color-brand-primary)] focus:outline-none focus:ring-1 focus:ring-[var(--color-focus-ring)] transition-colors cursor-pointer hover:bg-[var(--color-surface-hover)] max-w-full"
        >
          <option value="all">All Portfolios</option>
          {portfolios.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.base_currency})
            </option>
          ))}
        </select>
        <span className="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-2 text-[var(--color-text-muted)]">
          <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
      </div>
    </div>
  );
};
