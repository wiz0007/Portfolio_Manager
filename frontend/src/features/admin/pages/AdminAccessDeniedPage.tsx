import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { Button } from '@/shared/ui/Button';

interface AdminAccessDeniedPageProps {
  message?: string;
}

export const AdminAccessDeniedPage: React.FC<AdminAccessDeniedPageProps> = ({ message }) => {
  return (
    <div
      data-testid="admin-access-denied"
      className="flex min-h-screen items-center justify-center bg-theme-bg text-theme-text px-4"
    >
      <div className="max-w-md w-full rounded-2xl border border-theme-border bg-theme-card p-8 text-center shadow-lg">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-rose-500/10 text-rose-500">
          <ShieldAlert className="h-6 w-6" />
        </div>
        <h1 className="text-xl font-bold text-theme-text">Administrator Access Denied</h1>
        <p className="mt-2 text-sm text-theme-text-muted">
          {message ||
            'Your account does not hold active administrator privileges to access the Admin Panel.'}
        </p>
        <div className="mt-6 flex flex-col sm:flex-row gap-3 justify-center">
          <Link to="/dashboard">
            <Button variant="primary">Return to Dashboard</Button>
          </Link>
          <Link to="/login">
            <Button variant="secondary">Switch Account</Button>
          </Link>
        </div>
      </div>
    </div>
  );
};
