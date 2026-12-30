import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  ArrowLeftRight,
  Briefcase,
  Coins,
  Layers,
  LayoutDashboard,
  ShieldCheck,
  TrendingUp,
  Users,
  X,
} from 'lucide-react';
import { AdminNavItem } from '../types/admin';

export const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  { id: 'dashboard', label: 'Dashboard', path: '/admin-panel/dashboard', available: true },
  { id: 'users', label: 'Users', path: '/admin-panel/users', available: true },
  { id: 'portfolios', label: 'Portfolios', path: '/admin-panel/portfolios', available: true },
  { id: 'investments', label: 'Investments', path: '/admin-panel/investments', available: true },
  { id: 'assets', label: 'Asset Holdings', path: '/admin-panel/assets', available: true },
  { id: 'valuations', label: 'Valuations', path: '/admin-panel/valuations', available: true },
  { id: 'transactions', label: 'Transactions', path: '/admin-panel/transactions', available: true },
  { id: 'activity-logs', label: 'Activity Logs', path: '/admin-panel/activity-logs', available: true },
];

const NAV_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  dashboard: LayoutDashboard,
  users: Users,
  portfolios: Briefcase,
  investments: Coins,
  assets: Layers,
  valuations: TrendingUp,
  transactions: ArrowLeftRight,
  'activity-logs': Activity,
};

interface AdminSidebarProps {
  onCloseMobile?: () => void;
}

export const AdminSidebar: React.FC<AdminSidebarProps> = ({ onCloseMobile }) => {
  return (
    <div className="flex flex-col h-full">
      <div className="h-16 flex items-center justify-between px-6 border-b border-theme-border">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-theme-primary text-theme-text-inverse shadow-md">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-theme-text">Admin Console</div>
            <div className="text-[10px] text-theme-primary font-medium">Portfolio Manager</div>
          </div>
        </div>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="p-1.5 text-theme-text-muted hover:text-theme-text md:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-6">
        <div>
          <div className="px-2 mb-2 text-[11px] font-semibold tracking-wider text-theme-text-muted uppercase">
            Administration
          </div>
          <nav aria-label="Admin navigation" className="space-y-1">
            {ADMIN_NAV_ITEMS.map((item) => {
              const Icon = NAV_ICONS[item.id] || LayoutDashboard;
              if (item.available && item.path) {
                return (
                  <NavLink
                    key={item.id}
                    to={item.path}
                    onClick={onCloseMobile}
                    className={({ isActive }) =>
                      `flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-theme-primary-subtle text-theme-primary border border-theme-primary/30'
                          : 'text-theme-text-muted hover:text-theme-text hover:bg-theme-hover'
                      }`
                    }
                  >
                    <span className="flex items-center gap-3">
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </span>
                  </NavLink>
                );
              }

              return (
                <button
                  key={item.id}
                  type="button"
                  disabled
                  aria-disabled="true"
                  title={`${item.label} will be introduced in a subsequent sprint`}
                  className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium text-theme-text-muted/60 cursor-not-allowed select-none"
                >
                  <span className="flex items-center gap-3">
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </span>
                  <span className="text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-theme-card border border-theme-border text-theme-text-muted">
                    {item.plannedSprint || 'Planned'}
                  </span>
                </button>
              );
            })}
          </nav>
        </div>
      </div>

      <div className="p-4 border-t border-theme-border">
        <NavLink
          to="/dashboard"
          className="flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-theme-text-secondary hover:text-theme-text hover:bg-theme-hover transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Return to Customer App</span>
        </NavLink>
      </div>
    </div>
  );
};
