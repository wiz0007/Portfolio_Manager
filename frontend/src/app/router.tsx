import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
<<<<<<< Updated upstream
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
import { ProtectedRoute } from './layouts/ProtectedRoute';
import { PublicOnlyRoute } from './layouts/PublicOnlyRoute';
import { AuthenticatedLayout } from './layouts/AuthenticatedLayout';
import {
  AdminDashboardPage,
  AdminInvestmentDetailPage,
  AdminInvestmentsPage,
  AdminLayout,
  AdminPortfolioDetailPage,
  AdminPortfoliosPage,
  AdminProtectedRoute,
  UserDetailsPage,
  UsersPage,
} from '@/features/admin';
=======
import { LoadingState } from '@/design-system';
import { ProtectedRoute } from './layouts/ProtectedRoute';
import { PublicOnlyRoute } from './layouts/PublicOnlyRoute';
import { AuthenticatedLayout } from './layouts/AuthenticatedLayout';

const LoginPage = lazy(() =>
  import('@/features/authentication/pages/LoginPage').then((m) => ({ default: m.LoginPage }))
);
const RegisterPage = lazy(() =>
  import('@/features/authentication/pages/RegisterPage').then((m) => ({ default: m.RegisterPage }))
);
const ForgotPasswordPage = lazy(() =>
  import('@/features/authentication/pages/ForgotPasswordPage').then((m) => ({ default: m.ForgotPasswordPage }))
);
const ResetPasswordPage = lazy(() =>
  import('@/features/authentication/pages/ResetPasswordPage').then((m) => ({ default: m.ResetPasswordPage }))
);
const VerifyEmailPage = lazy(() =>
  import('@/features/authentication/pages/VerifyEmailPage').then((m) => ({ default: m.VerifyEmailPage }))
);
const DashboardPage = lazy(() =>
  import('@/features/dashboard/pages/DashboardPage').then((m) => ({ default: m.DashboardPage }))
);
const PortfoliosPage = lazy(() =>
  import('@/features/portfolios/pages/PortfoliosPage').then((m) => ({ default: m.PortfoliosPage }))
);
const PortfolioCreatePage = lazy(() =>
  import('@/features/portfolios/pages/PortfolioCreatePage').then((m) => ({ default: m.PortfolioCreatePage }))
);
const PortfolioDetailPage = lazy(() =>
  import('@/features/portfolios/pages/PortfolioDetailPage').then((m) => ({ default: m.PortfolioDetailPage }))
);
const PortfolioEditPage = lazy(() =>
  import('@/features/portfolios/pages/PortfolioEditPage').then((m) => ({ default: m.PortfolioEditPage }))
);
const InvestmentCreatePage = lazy(() =>
  import('@/features/investments/pages/InvestmentCreatePage').then((m) => ({ default: m.InvestmentCreatePage }))
);
const MarketOverviewPage = lazy(() =>
  import('@/features/market-data/pages/MarketOverviewPage').then((m) => ({ default: m.MarketOverviewPage }))
);
const MarketInstrumentDetailPage = lazy(() =>
  import('@/features/market-data/pages/MarketInstrumentDetailPage').then((m) => ({
    default: m.MarketInstrumentDetailPage,
  }))
);
const AnalyticsPage = lazy(() =>
  import('@/features/analytics/pages/AnalyticsPage').then((m) => ({ default: m.AnalyticsPage }))
);
const WatchlistPage = lazy(() =>
  import('@/features/watchlists/pages/WatchlistPage').then((m) => ({ default: m.WatchlistPage }))
);
const InstrumentDetailPage = lazy(() =>
  import('@/features/watchlists/pages/InstrumentDetailPage').then((m) => ({ default: m.InstrumentDetailPage }))
);
const ProfilePage = lazy(() =>
  import('@/features/settings/pages/ProfilePage').then((m) => ({ default: m.ProfilePage }))
);
const AccountPage = lazy(() =>
  import('@/features/settings/pages/AccountPage').then((m) => ({ default: m.AccountPage }))
);

const RouteSuspense: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <Suspense fallback={<LoadingState message="Loading page..." size="lg" />}>{children}</Suspense>
);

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
>>>>>>> Stashed changes

export const AppRouter: React.FC = () => {
  return (
    <Routes>
      {/* Public-only routes (redirect to /dashboard if already logged in) */}
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<RouteSuspense><LoginPage /></RouteSuspense>} />
        <Route path="/register" element={<RouteSuspense><RegisterPage /></RouteSuspense>} />
        <Route path="/forgot-password" element={<RouteSuspense><ForgotPasswordPage /></RouteSuspense>} />
      </Route>

      {/* Universal routes (accessible whether logged in or out) */}
      <Route path="/verify-email" element={<RouteSuspense><VerifyEmailPage /></RouteSuspense>} />
      <Route path="/reset-password" element={<RouteSuspense><ResetPasswordPage /></RouteSuspense>} />

      {/* Protected routes (redirect to /login if unauthenticated) */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AuthenticatedLayout />}>
          <Route path="/dashboard" element={<RouteSuspense><DashboardPage /></RouteSuspense>} />
          <Route path="/portfolios" element={<RouteSuspense><PortfoliosPage /></RouteSuspense>} />
          <Route path="/portfolios/new" element={<RouteSuspense><PortfolioCreatePage /></RouteSuspense>} />
          <Route path="/portfolios/:id" element={<RouteSuspense><PortfolioDetailPage /></RouteSuspense>} />
          <Route path="/portfolios/:id/edit" element={<RouteSuspense><PortfolioEditPage /></RouteSuspense>} />
          <Route path="/markets" element={<RouteSuspense><MarketOverviewPage /></RouteSuspense>} />
          <Route path="/markets/:id" element={<RouteSuspense><MarketInstrumentDetailPage /></RouteSuspense>} />
          <Route path="/investments/new" element={<RouteSuspense><InvestmentCreatePage /></RouteSuspense>} />
          <Route path="/analytics" element={<RouteSuspense><AnalyticsPage /></RouteSuspense>} />
          <Route path="/watchlist" element={<RouteSuspense><WatchlistPage /></RouteSuspense>} />
          <Route path="/instruments/:id" element={<RouteSuspense><InstrumentDetailPage /></RouteSuspense>} />
          <Route path="/watchlist/instruments/:id" element={<RouteSuspense><InstrumentDetailPage /></RouteSuspense>} />
          <Route path="/settings/profile" element={<RouteSuspense><ProfilePage /></RouteSuspense>} />
          <Route path="/settings/account" element={<RouteSuspense><AccountPage /></RouteSuspense>} />
        </Route>
      </Route>

      {/* Admin routes (completely separate from customer layout and guarded by /api/v1/admin/me/) */}
      <Route path="/admin-panel" element={<AdminProtectedRoute />}>
        <Route element={<AdminLayout />}>
          <Route index element={<Navigate to="/admin-panel/dashboard" replace />} />
          <Route path="dashboard" element={<AdminDashboardPage />} />
          <Route path="users" element={<UsersPage />} />
          <Route path="users/:userId" element={<UserDetailsPage />} />
          <Route path="portfolios" element={<AdminPortfoliosPage />} />
          <Route path="portfolios/:portfolioId" element={<AdminPortfolioDetailPage />} />
          <Route path="investments" element={<AdminInvestmentsPage />} />
          <Route path="investments/:investmentId" element={<AdminInvestmentDetailPage />} />
        </Route>
      </Route>

      {/* Fallback & Root redirect */}
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
};
