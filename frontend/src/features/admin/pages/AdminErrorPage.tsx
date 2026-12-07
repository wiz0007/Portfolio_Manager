import React from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, RefreshCw, WifiOff } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';

interface AdminErrorPageProps {
  error: unknown;
  onRetry: () => void;
}

export const AdminErrorPage: React.FC<AdminErrorPageProps> = ({ error, onRetry }) => {
  const isServerError = error instanceof ApiClientError && error.status >= 500;
  const title = isServerError
    ? 'Administrative Service Unavailable'
    : 'Unable to Verify Admin Session';
  const description = isServerError
    ? `The backend returned a server error (${error.status}) while verifying your administrative session.`
    : 'A network or connection issue prevented verifying your administrative session with the server.';

  return (
    <div
      data-testid="admin-error-page"
      className="flex min-h-screen items-center justify-center bg-theme-bg text-theme-text px-4"
    >
      <div className="max-w-md w-full rounded-2xl border border-theme-border bg-theme-card p-8 text-center shadow-lg">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-amber-500/10 text-amber-500">
          {isServerError ? <AlertTriangle className="h-6 w-6" /> : <WifiOff className="h-6 w-6" />}
        </div>
        <h1 className="text-xl font-bold text-theme-text">{title}</h1>
        <p className="mt-2 text-sm text-theme-text-muted">{description}</p>
        <div className="mt-6 flex flex-col sm:flex-row gap-3 justify-center">
          <Button type="button" variant="primary" onClick={onRetry}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Retry Verification
          </Button>
          <Link to="/dashboard">
            <Button variant="secondary">Return to App</Button>
          </Link>
        </div>
      </div>
    </div>
  );
};
