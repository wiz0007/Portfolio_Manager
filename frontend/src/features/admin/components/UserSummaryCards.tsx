import React from 'react';
import { Briefcase, CheckCircle2, Coins, Layers, XCircle } from 'lucide-react';
import { AdminUserDetail } from '../types/adminUser';
import { formatCurrencyAmount } from '../utils/formatActivity';

interface UserSummaryCardsProps {
  summary: AdminUserDetail['portfolio_summary'];
}

export const UserSummaryCards: React.FC<UserSummaryCardsProps> = ({ summary }) => {
  const cards = [
    {
      label: 'Total Portfolios',
      value: String(summary.total_portfolios),
      icon: Briefcase,
      sub: 'Owned containers',
    },
    {
      label: 'Total Asset Items',
      value: String(summary.total_investments),
      icon: Layers,
      sub: 'Active + closed holdings',
    },
    {
      label: 'Active Investments',
      value: String(summary.active_investments),
      icon: CheckCircle2,
      sub: `${summary.closed_investments} closed`,
    },
    {
      label: 'Closed Investments',
      value: String(summary.closed_investments),
      icon: XCircle,
      sub: 'Historical positions',
    },
    {
      label: 'Aggregate Valuation',
      value: formatCurrencyAmount(summary.aggregate_current_value, summary.reporting_currency),
      icon: Coins,
      sub:
        summary.unconverted_holdings_count > 0
          ? `${summary.unconverted_holdings_count} missing FX (${summary.missing_fx_currencies.join(', ')})`
          : summary.missing_valuation_count > 0
          ? `${summary.missing_valuation_count} missing valuation`
          : summary.valuation_status === 'NO_HOLDINGS'
          ? 'No active holdings'
          : `Normalized to ${summary.reporting_currency}`,
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="rounded-xl border border-theme-border bg-theme-card p-4 shadow-sm"
          >
            <div className="flex items-center justify-between text-xs text-theme-text-muted">
              <span>{card.label}</span>
              <Icon className="h-4 w-4 text-theme-primary" />
            </div>
            <div className="mt-2 text-lg font-bold text-theme-text truncate">{card.value}</div>
            <div className="mt-1 text-[11px] text-theme-text-secondary truncate">{card.sub}</div>
          </div>
        );
      })}
    </div>
  );
};
