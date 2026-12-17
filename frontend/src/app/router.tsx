import React from 'react';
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
