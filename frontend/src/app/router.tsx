import React, { Suspense, lazy } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { LoginPage } from '@/features/authentication/pages/LoginPage';
import { RegisterPage } from '@/features/authentication/pages/RegisterPage';
import { ForgotPasswordPage } from '@/features/authentication/pages/ForgotPasswordPage';
import { ResetPasswordPage } from '@/features/authentication/pages/ResetPasswordPage';
import { VerifyEmailPage } from '@/features/authentication/pages/VerifyEmailPage';
import { DashboardPage } from '@/features/dashboard/pages/DashboardPage';
import { PortfoliosPage } from '@/features/portfolios/pages/PortfoliosPage';
import { PortfolioCreatePage } from '@/features/portfolios/pages/PortfolioCreatePage';
import { PortfolioDetailPage } from '@/features/portfolios/pages/PortfolioDetailPage';
import { PortfolioEditPage } from '@/features/portfolios/pages/PortfolioEditPage';
import { InvestmentCreatePage } from '@/features/investments/pages/InvestmentCreatePage';
import { MarketOverviewPage } from '@/features/market-data/pages/MarketOverviewPage';
import { MarketInstrumentDetailPage } from '@/features/market-data/pages/MarketInstrumentDetailPage';
import { ProfilePage } from '@/features/settings/pages/ProfilePage';
import { AccountPage } from '@/features/settings/pages/AccountPage';
import { AnalyticsPage } from '@/features/analytics/pages/AnalyticsPage';
import { WatchlistPage } from '@/features/watchlists/pages/WatchlistPage';
import { InstrumentDetailPage } from '@/features/watchlists/pages/InstrumentDetailPage';
import { LoadingState } from '@/design-system';
import { ProtectedRoute } from './layouts/ProtectedRoute';
import { PublicOnlyRoute } from './layouts/PublicOnlyRoute';
import { AuthenticatedLayout } from './layouts/AuthenticatedLayout';

const AdminProtectedRoute = lazy(() =>
  import('@/features/admin/routes/AdminProtectedRoute').then((m) => ({ default: m.AdminProtectedRoute }))
);
const AdminLayout = lazy(() =>
  import('@/features/admin/layouts/AdminLayout').then((m) => ({ default: m.AdminLayout }))
);
const AdminDashboardPage = lazy(() =>
  import('@/features/admin/pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
);
const UsersPage = lazy(() =>
  import('@/features/admin/pages/UsersPage').then((m) => ({ default: m.UsersPage }))
);
const UserDetailsPage = lazy(() =>
  import('@/features/admin/pages/UserDetailsPage').then((m) => ({ default: m.UserDetailsPage }))
);
const AdminPortfoliosPage = lazy(() =>
  import('@/features/admin/pages/AdminPortfoliosPage').then((m) => ({ default: m.AdminPortfoliosPage }))
);
const AdminPortfolioDetailPage = lazy(() =>
  import('@/features/admin/pages/AdminPortfolioDetailPage').then((m) => ({ default: m.AdminPortfolioDetailPage }))
);
const AdminInvestmentsPage = lazy(() =>
  import('@/features/admin/pages/AdminInvestmentsPage').then((m) => ({ default: m.AdminInvestmentsPage }))
);
const AdminInvestmentDetailPage = lazy(() =>
  import('@/features/admin/pages/AdminInvestmentDetailPage').then((m) => ({ default: m.AdminInvestmentDetailPage }))
);

const AdminSuspense: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <Suspense fallback={<LoadingState message="Loading admin portal..." size="lg" />}>{children}</Suspense>
);

export const AppRouter: React.FC = () => {
  return (
    <Routes>
      {/* Public-only routes (redirect to /dashboard if already logged in) */}
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Route>

      {/* Universal routes (accessible whether logged in or out) */}
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      {/* Protected routes (redirect to /login if unauthenticated) */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AuthenticatedLayout />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/portfolios" element={<PortfoliosPage />} />
          <Route path="/portfolios/new" element={<PortfolioCreatePage />} />
          <Route path="/portfolios/:id" element={<PortfolioDetailPage />} />
          <Route path="/portfolios/:id/edit" element={<PortfolioEditPage />} />
          <Route path="/markets" element={<MarketOverviewPage />} />
          <Route path="/markets/:id" element={<MarketInstrumentDetailPage />} />
          <Route path="/investments/new" element={<InvestmentCreatePage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/watchlist" element={<WatchlistPage />} />
          <Route path="/instruments/:id" element={<InstrumentDetailPage />} />
          <Route path="/watchlist/instruments/:id" element={<InstrumentDetailPage />} />
          <Route path="/settings/profile" element={<ProfilePage />} />
          <Route path="/settings/account" element={<AccountPage />} />
        </Route>
      </Route>

      {/* Admin routes (code-split from customer bundle and guarded by /api/v1/admin/me/) */}
      <Route
        path="/admin-panel"
        element={
          <AdminSuspense>
            <AdminProtectedRoute />
          </AdminSuspense>
        }
      >
        <Route
          element={
            <AdminSuspense>
              <AdminLayout />
            </AdminSuspense>
          }
        >
          <Route index element={<Navigate to="/admin-panel/dashboard" replace />} />
          <Route path="dashboard" element={<AdminSuspense><AdminDashboardPage /></AdminSuspense>} />
          <Route path="users" element={<AdminSuspense><UsersPage /></AdminSuspense>} />
          <Route path="users/:userId" element={<AdminSuspense><UserDetailsPage /></AdminSuspense>} />
          <Route path="portfolios" element={<AdminSuspense><AdminPortfoliosPage /></AdminSuspense>} />
          <Route path="portfolios/:portfolioId" element={<AdminSuspense><AdminPortfolioDetailPage /></AdminSuspense>} />
          <Route path="investments" element={<AdminSuspense><AdminInvestmentsPage /></AdminSuspense>} />
          <Route path="investments/:investmentId" element={<AdminSuspense><AdminInvestmentDetailPage /></AdminSuspense>} />
        </Route>
      </Route>

      {/* Fallback & Root redirect */}
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
};
