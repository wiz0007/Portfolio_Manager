import React from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';
import { AdminUserListItem } from '../types/adminUser';
import { formatAccountDuration } from '../utils/formatAccountDuration';
import { formatCurrencyAmount, formatExactTimestamp, formatRelativeActivity } from '../utils/formatActivity';
import { UserActivityDisplay } from './UserActivityDisplay';
import { UserStatusBadge } from './UserStatusBadge';

interface UserTableProps {
  users: AdminUserListItem[];
  ordering: string;
  onSortChange: (field: string) => void;
  onSelectUser: (userId: string) => void;
}

const COLUMNS: Array<{
  key: string;
  label: string;
  sortKey?: string;
  align?: 'left' | 'right';
}> = [
  { key: 'full_name', label: 'Name', sortKey: 'full_name' },
  { key: 'email', label: 'Email', sortKey: 'email' },
  { key: 'date_joined', label: 'Joined', sortKey: 'date_joined' },
  { key: 'using_since', label: 'Using Since' },
  { key: 'last_login', label: 'Last Login', sortKey: 'last_login' },
  { key: 'last_activity_at', label: 'Last Active', sortKey: 'last_activity_at' },
  { key: 'portfolio_count', label: 'Portfolios', sortKey: 'portfolio_count', align: 'right' },
  { key: 'investment_count', label: 'Asset Items', sortKey: 'investment_count', align: 'right' },
  { key: 'current_portfolio_value', label: 'Portfolio Value', sortKey: 'current_portfolio_value', align: 'right' },
  { key: 'status', label: 'Status' },
];

export const UserTable: React.FC<UserTableProps> = ({
  users,
  ordering,
  onSortChange,
  onSelectUser,
}) => {
  const renderSortIcon = (sortKey?: string) => {
    if (!sortKey) return null;
    if (ordering === sortKey) return <ArrowUp className="h-3.5 w-3.5 text-theme-primary" />;
    if (ordering === `-${sortKey}`) return <ArrowDown className="h-3.5 w-3.5 text-theme-primary" />;
    return <ArrowUpDown className="h-3.5 w-3.5 opacity-40" />;
  };

  return (
    <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-card shadow-sm">
      <table className="min-w-full divide-y divide-theme-border text-sm">
        <thead className="bg-theme-surface/70">
          <tr>
            {COLUMNS.map((col) => (
              <th
                key={col.key}
                scope="col"
                className={`px-4 py-3 text-xs font-semibold uppercase tracking-wider text-theme-text-muted whitespace-nowrap ${
                  col.align === 'right' ? 'text-right' : 'text-left'
                }`}
              >
                {col.sortKey ? (
                  <button
                    type="button"
                    onClick={() => onSortChange(col.sortKey!)}
                    className={`inline-flex items-center gap-1 hover:text-theme-text transition-colors ${
                      col.align === 'right' ? 'flex-row-reverse' : ''
                    }`}
                  >
                    <span>{col.label}</span>
                    {renderSortIcon(col.sortKey)}
                  </button>
                ) : (
                  col.label
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-theme-border">
          {users.map((u) => (
            <tr
              key={u.id}
              tabIndex={0}
              onClick={() => onSelectUser(u.id)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectUser(u.id);
                }
              }}
              className="hover:bg-theme-hover/60 focus-visible:bg-theme-hover/60 cursor-pointer transition-colors"
            >
              <td className="px-4 py-3 font-medium text-theme-text whitespace-nowrap">
                <div className="flex items-center gap-2">
                  <span>{u.full_name || '—'}</span>
                  {u.is_superuser && (
                    <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded bg-amber-500/10 text-amber-500 border border-amber-500/20">
                      Superuser
                    </span>
                  )}
                  {u.is_demo && (
                    <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded bg-theme-primary-subtle text-theme-primary">
                      Demo
                    </span>
                  )}
                </div>
              </td>
              <td className="px-4 py-3 text-theme-text-secondary whitespace-nowrap">{u.email}</td>
              <td className="px-4 py-3 text-xs text-theme-text-secondary whitespace-nowrap" title={formatExactTimestamp(u.date_joined)}>
                {new Date(u.date_joined).toLocaleDateString()}
              </td>
              <td className="px-4 py-3 text-xs text-theme-text-secondary whitespace-nowrap">
                {u.account_duration || formatAccountDuration(u.date_joined)}
              </td>
              <td className="px-4 py-3 text-xs text-theme-text-secondary whitespace-nowrap" title={formatExactTimestamp(u.last_login)}>
                {formatRelativeActivity(u.last_login, { neverLabel: 'Never logged in', prefix: '' })}
              </td>
              <td className="px-4 py-3 whitespace-nowrap">
                <UserActivityDisplay timestamp={u.last_activity_at} />
              </td>
              <td className="px-4 py-3 text-right font-mono text-theme-text">{u.portfolio_count}</td>
              <td className="px-4 py-3 text-right font-mono text-theme-text">
                {u.investment_count}
              </td>
              <td className="px-4 py-3 text-right font-mono text-theme-text whitespace-nowrap">
                {u.valuation_status === 'NO_HOLDINGS' ? (
                  <span className="text-theme-text-muted">—</span>
                ) : (
                  <div>
                    <span>{formatCurrencyAmount(u.current_portfolio_value, u.base_currency)}</span>
                    {u.unconverted_holdings_count > 0 && (
                      <div className="text-[10px] text-amber-500">
                        +{u.unconverted_holdings_count} unconverted
                      </div>
                    )}
                  </div>
                )}
              </td>
              <td className="px-4 py-3 whitespace-nowrap">
                <UserStatusBadge isActive={u.is_active} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
