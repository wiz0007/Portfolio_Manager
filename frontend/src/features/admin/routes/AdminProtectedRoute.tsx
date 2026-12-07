import React, { useEffect } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import {
  clearAdminSensitiveQueries,
  isAuthFailure,
  useAdminSession,
} from '../hooks/useAdminSession';
import { AdminAccessDeniedPage } from '../pages/AdminAccessDeniedPage';
import { AdminErrorPage } from '../pages/AdminErrorPage';

export const AdminProtectedRoute: React.FC = () => {
  const queryClient = useQueryClient();
  const { data: admin, isLoading, isError, error, refetch } = useAdminSession();
  const location = useLocation();

  const unauthorizedSession =
    !isLoading && ((isError && isAuthFailure(error)) || (Boolean(admin) && (!admin!.is_active || !admin!.is_staff)));

  useEffect(() => {
    if (unauthorizedSession) {
      clearAdminSensitiveQueries(queryClient);
    }
  }, [unauthorizedSession, queryClient]);

  if (isLoading) {
    return (
      <div
        data-testid="admin-auth-loading"
        className="flex min-h-screen flex-col items-center justify-center bg-theme-bg text-theme-text"
      >
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-theme-primary text-theme-text-inverse shadow-lg animate-pulse mb-4">
          <ShieldCheck className="h-7 w-7" />
        </div>
        <p className="text-sm font-medium text-theme-text-muted">
          Verifying administrator authorization...
        </p>
      </div>
    );
  }

  if (isError) {
    if (error instanceof ApiClientError && error.status === 401) {
      return <Navigate to="/login" state={{ from: location }} replace />;
    }

    if (error instanceof ApiClientError && error.status === 403) {
      return <AdminAccessDeniedPage message={error.message} />;
    }

    return <AdminErrorPage error={error} onRetry={() => refetch()} />;
  }

  if (!admin || !admin.is_active || !admin.is_staff) {
    return <AdminAccessDeniedPage />;
  }

  return <Outlet />;
};
