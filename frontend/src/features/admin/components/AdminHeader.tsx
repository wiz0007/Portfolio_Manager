import React from 'react';
import { LogOut, Menu, Shield } from 'lucide-react';
import { ThemeToggle } from '@/design-system';
import { Button } from '@/shared/ui/Button';
import { AdminSession } from '../types/admin';

interface AdminHeaderProps {
  admin?: AdminSession;
  onOpenMobileMenu: () => void;
  onLogout: () => void;
  isLoggingOut: boolean;
}

export const AdminHeader: React.FC<AdminHeaderProps> = ({
  admin,
  onOpenMobileMenu,
  onLogout,
  isLoggingOut,
}) => {
  const roleLabel = admin?.is_superuser ? 'Superuser' : 'Staff Admin';

  return (
    <header className="h-16 sticky top-0 z-30 border-b border-theme-border bg-theme-surface/90 backdrop-blur-md px-4 sm:px-6 flex items-center justify-between shrink-0">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open admin navigation"
          className="p-2 rounded-lg text-theme-text-muted hover:text-theme-text hover:bg-theme-hover md:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-base sm:text-lg font-semibold text-theme-text">
            Admin Foundation
          </h1>
        </div>
      </div>

      <div className="flex items-center gap-3">
        {admin && (
          <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-theme-card border border-theme-border text-xs">
            <Shield className="h-3.5 w-3.5 text-theme-primary" />
            <span className="font-medium text-theme-text">{admin.full_name || admin.email}</span>
            <span className="px-1.5 py-0.5 rounded bg-theme-primary-subtle text-theme-primary font-semibold text-[10px]">
              {roleLabel}
            </span>
          </div>
        )}
        <ThemeToggle variant="compact" />
        <Button
          variant="ghost"
          size="sm"
          onClick={onLogout}
          disabled={isLoggingOut}
          title="Log out"
          aria-label="Log out"
          className="text-theme-text-muted hover:text-theme-negative"
        >
          <LogOut className="h-4 w-4 mr-1.5" />
          <span className="hidden sm:inline">Log out</span>
        </Button>
      </div>
    </header>
  );
};
