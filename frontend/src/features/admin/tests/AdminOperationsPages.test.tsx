import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/app/providers';
import { ApiClientError } from '@/services/api/client';
import { adminApi } from '@/features/admin/api/adminApi';
import { operationsApi } from '@/features/admin/api/operationsApi';
import { AdminProtectedRoute } from '@/features/admin/routes/AdminProtectedRoute';
import { AdminLayout } from '@/features/admin/layouts/AdminLayout';
import { AdminValuationsPage } from '@/features/admin/pages/AdminValuationsPage';
import { AdminTransactionsPage } from '@/features/admin/pages/AdminTransactionsPage';
import { AdminActivityLogsPage } from '@/features/admin/pages/AdminActivityLogsPage';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/admin/api/adminApi', () => ({
  adminApi: {
    getSession: vi.fn(),
  },
}));

vi.mock('@/features/admin/api/operationsApi', () => ({
  operationsApi: {
    getValuations: vi.fn(),
    getTransactions: vi.fn(),
    getActivityLogs: vi.fn(),
    getUserInactivity: vi.fn(),
  },
}));

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useLogout: vi.fn(),
}));

const VALID_ADMIN_SESSION = {
  id: 'admin-1',
  full_name: 'Ayush Admin',
  email: 'admin@example.com',
  is_staff: true,
  is_superuser: true,
  is_active: true,
  is_email_verified: true,
  permissions: {
    can_access_admin_panel: true,
    can_manage_groups_and_permissions: true,
    is_superuser: true,
  },
};

const ACTIVITY_TIMELINE_PAYLOAD = {
  count: 2,
  next: null,
  previous: null,
  page: 1,
  page_size: 25,
  total_pages: 1,
  summary: {
    total_events: 2,
    users_in_scope: 5,
    inactive_over_threshold_count: 2,
    active_last_7d_count: 3,
    portfolios_created_total: 4,
    min_inactivity_days: 30,
    include_read_logs: false,
  },
  results: [
    {
      id: 'portfolio-created-port-1',
      event_type: 'PORTFOLIO_CREATED' as const,
      category: 'PORTFOLIO' as const,
      severity: 'INFO' as const,
      occurred_at: '2026-12-20T09:15:00Z',
      title: 'Portfolio created',
      description: "Portfolio 'Recent Core Portfolio' (INR, Active) created by Active Investor.",
      user: {
        id: 'user-active-1',
        full_name: 'Active Investor',
        email: 'active@example.com',
        is_active: true,
        is_demo: false,
      },
      user_inactivity: {
        is_inactive_alert: false,
        inactivity_period_days: null,
        inactivity_period_label: null,
        inactivity_threshold_days: 30,
        last_seen_at: '2026-12-28T10:00:00Z',
        activity_source: 'ACTIVITY' as const,
      },
      portfolio: {
        id: 'port-1',
        name: 'Recent Core Portfolio',
        base_currency: 'INR',
        is_archived: false,
      },
      investment: null,
      metadata: { base_currency: 'INR' },
    },
    {
      id: 'user-inactive-user-stale-1',
      event_type: 'USER_INACTIVE_ALERT' as const,
      category: 'INACTIVITY' as const,
      severity: 'WARNING' as const,
      occurred_at: '2026-12-24T10:00:00Z',
      title: 'Inactive over 30 days',
      description: 'Dormant Investor has been inactive for 35 days (last seen via login).',
      user: {
        id: 'user-stale-1',
        full_name: 'Dormant Investor',
        email: 'dormant@example.com',
        is_active: true,
        is_demo: false,
      },
      user_inactivity: {
        is_inactive_alert: true,
        inactivity_period_days: 35,
        inactivity_period_label: '35 days inactive',
        inactivity_threshold_days: 30,
        last_seen_at: '2026-11-24T10:00:00Z',
        activity_source: 'LOGIN' as const,
      },
      portfolio: null,
      investment: null,
      metadata: { inactivity_period_days: 35 },
    },
  ],
};

const INACTIVE_ONLY_PAYLOAD = {
  count: 1,
  next: null,
  previous: null,
  page: 1,
  page_size: 25,
  total_pages: 1,
  summary: {
    total_users_evaluated: 2,
    inactive_over_threshold_count: 1,
    active_within_threshold_count: 1,
    threshold_days: 30,
    inactive_only: true,
  },
  results: [
    {
      user: {
        id: 'user-stale-1',
        full_name: 'Dormant Investor',
        email: 'dormant@example.com',
        is_active: true,
        is_demo: false,
      },
      date_joined: '2026-08-01T08:00:00Z',
      account_tenure_label: '4 months',
      email_verified_at: '2026-08-01T08:05:00Z',
      last_login: '2026-11-18T10:00:00Z',
      last_activity_at: null,
      last_seen_at: '2026-11-18T10:00:00Z',
      activity_source: 'LOGIN' as const,
      inactivity_threshold_days: 30,
      is_inactive_alert: true,
      inactivity_period_days: 42,
      inactivity_period_label: '42 days inactive',
      portfolio_count: 1,
      earliest_portfolio_created_at: '2026-08-05T10:00:00Z',
      latest_portfolio_created_at: '2026-08-05T10:00:00Z',
      investment_count: 2,
    },
  ],
};

const ALL_PRESENCE_PAYLOAD = {
  ...INACTIVE_ONLY_PAYLOAD,
  count: 2,
  summary: {
    ...INACTIVE_ONLY_PAYLOAD.summary,
    inactive_only: false,
  },
  results: [
    ...INACTIVE_ONLY_PAYLOAD.results,
    {
      user: {
        id: 'user-active-1',
        full_name: 'Active Investor',
        email: 'active@example.com',
        is_active: true,
        is_demo: false,
      },
      date_joined: '2026-12-01T08:00:00Z',
      account_tenure_label: '29 days',
      email_verified_at: '2026-12-01T08:05:00Z',
      last_login: '2026-12-28T09:00:00Z',
      last_activity_at: '2026-12-28T10:00:00Z',
      last_seen_at: '2026-12-28T10:00:00Z',
      activity_source: 'ACTIVITY' as const,
      inactivity_threshold_days: 30,
      is_inactive_alert: false,
      inactivity_period_days: null,
      inactivity_period_label: null,
      portfolio_count: 1,
      earliest_portfolio_created_at: '2026-12-20T09:15:00Z',
      latest_portfolio_created_at: '2026-12-20T09:15:00Z',
      investment_count: 3,
    },
  ],
};

const VALUATIONS_PAYLOAD = {
  count: 1,
  next: null,
  previous: null,
  results: [
    {
      id: 'val-1',
      valuation_date: '2026-12-01',
      amount: '62000.0000',
      currency: 'INR',
      valuation_method: 'MARKET_PRICE',
      source: 'MARKET_FEED',
      source_reference: 'NSE:INFY',
      observed_at: '2026-12-01T15:30:00Z',
      notes: '',
      created_at: '2026-12-01T15:31:00Z',
      created_by_email: 'active@example.com',
      investment: {
        id: 'inv-1',
        display_name: 'Infosys Ltd',
        category: 'equity',
        asset_type: 'STOCK',
        is_active: true,
      },
      portfolio: {
        id: 'port-1',
        name: 'Recent Core Portfolio',
        is_archived: false,
      },
      owner: {
        id: 'user-active-1',
        full_name: 'Active Investor',
        email: 'active@example.com',
        is_active: true,
        is_demo: false,
      },
    },
  ],
};

const TRANSACTIONS_PAYLOAD = {
  count: 1,
  next: null,
  previous: null,
  results: [
    {
      id: 'tx-rev-1',
      transaction_type: 'REVERSAL',
      transaction_date: '2026-11-20',
      units: null,
      price_per_unit: null,
      amount: '50000.0000',
      gross_amount: '50000.0000',
      fees: '0.0000',
      taxes: '0.0000',
      net_cash_flow: '-50000.0000',
      currency: 'INR',
      notes: 'Correction',
      reversal_of_id: 'tx-orig-1',
      reversal_reason: 'Duplicate entry correction',
      created_at: '2026-11-20T12:00:00Z',
      investment: {
        id: 'inv-1',
        display_name: 'Infosys Ltd',
        category: 'equity',
        asset_type: 'STOCK',
        is_active: true,
      },
      portfolio: {
        id: 'port-1',
        name: 'Recent Core Portfolio',
        is_archived: false,
      },
      owner: {
        id: 'user-active-1',
        full_name: 'Active Investor',
        email: 'active@example.com',
        is_active: true,
        is_demo: false,
      },
    },
  ],
};

function renderAdminOperationsApp(initialRoute: string) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, staleTime: 0 },
    },
  });

  const view = render(
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[initialRoute]}>
          <Routes>
            <Route path="/login" element={<div>Customer Login</div>} />
            <Route path="/dashboard" element={<div>Customer Dashboard</div>} />
            <Route path="/admin-panel" element={<AdminProtectedRoute />}>
              <Route element={<AdminLayout />}>
                <Route path="valuations" element={<AdminValuationsPage />} />
                <Route path="transactions" element={<AdminTransactionsPage />} />
                <Route path="activity-logs" element={<AdminActivityLogsPage />} />
                <Route path="users/:userId" element={<div>User Detail</div>} />
                <Route path="portfolios/:portfolioId" element={<div>Portfolio Detail</div>} />
                <Route path="investments/:investmentId" element={<div>Investment Detail</div>} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </ThemeProvider>
  );

  return { ...view, queryClient };
}

describe('Admin Valuations, Transactions & Activity Logs Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (authHooks.useLogout as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (adminApi.getSession as any).mockResolvedValue(VALID_ADMIN_SESSION);
    (operationsApi.getActivityLogs as any).mockResolvedValue(ACTIVITY_TIMELINE_PAYLOAD);
    (operationsApi.getUserInactivity as any).mockResolvedValue(INACTIVE_ONLY_PAYLOAD);
    (operationsApi.getValuations as any).mockResolvedValue(VALUATIONS_PAYLOAD);
    (operationsApi.getTransactions as any).mockResolvedValue(TRANSACTIONS_PAYLOAD);
  });

  it('renders activity timeline, KPI summary, and shows inactivity period strictly when >30 days', async () => {
    renderAdminOperationsApp('/admin-panel/activity-logs');

    // Wait for async timeline data to settle
    expect(await screen.findByText('Portfolio created')).toBeInTheDocument();
    expect(screen.getByText('Platform Activity Logs')).toBeInTheDocument();
    expect(screen.getByText('Inactive Users (> 30d)')).toBeInTheDocument();
    expect(screen.getByText('Portfolios Created')).toBeInTheDocument();
    expect(screen.getByText('Active in Last 7 Days')).toBeInTheDocument();

    expect(screen.getByText('Portfolio: Recent Core Portfolio')).toHaveAttribute(
      'href',
      '/admin-panel/portfolios/port-1'
    );
    // Only the >30d stale user displays an inactivity period badge; active users do not
    expect(screen.getAllByText(/days inactive/i)).toHaveLength(1);
    expect(screen.getByText('35 days inactive')).toBeInTheDocument();

    // Filter by PORTFOLIO_CREATED passes event_type filter cleanly
    fireEvent.change(screen.getByLabelText('Filter by event type'), {
      target: { value: 'PORTFOLIO_CREATED' },
    });
    await waitFor(() => {
      expect(operationsApi.getActivityLogs).toHaveBeenLastCalledWith(
        expect.objectContaining({ event_type: 'PORTFOLIO_CREATED', min_inactivity_days: 30 })
      );
    });

    // Switch to Inactivity (> 30d) & User Presence tab
    fireEvent.click(screen.getByRole('tab', { name: /Inactivity \(> 30d\) & User Presence/i }));
    await waitFor(() => {
      expect(screen.getByText('42 days inactive')).toBeInTheDocument();
    });
    expect(operationsApi.getUserInactivity).toHaveBeenCalledWith(
      expect.objectContaining({ inactive_only: true, min_inactivity_days: 30 })
    );

    // Switch to All Users Presence and confirm recent user shows Within 30d window
    (operationsApi.getUserInactivity as any).mockResolvedValueOnce(ALL_PRESENCE_PAYLOAD);
    fireEvent.change(screen.getByLabelText('Filter inactivity scope'), {
      target: { value: 'false' },
    });
    await waitFor(() => {
      expect(screen.getByText('Within 30d window')).toBeInTheDocument();
    });
    expect(screen.getByText('42 days inactive')).toBeInTheDocument();
  });

  it('renders global valuations table and forwards method filters', async () => {
    renderAdminOperationsApp('/admin-panel/valuations');

    const invLink = await screen.findByText('Infosys Ltd');
    expect(screen.getByText('Global Valuation Snapshots')).toBeInTheDocument();
    expect(invLink).toHaveAttribute('href', '/admin-panel/investments/inv-1');
    expect(screen.getByText(/MARKET_FEED · NSE:INFY/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Filter by valuation method'), {
      target: { value: 'MARKET_PRICE' },
    });
    await waitFor(() => {
      expect(operationsApi.getValuations).toHaveBeenLastCalledWith(
        expect.objectContaining({ valuation_method: 'MARKET_PRICE' })
      );
    });
  });

  it('renders global transactions table with reversals and evicts caches on 403', async () => {
    const { queryClient } = renderAdminOperationsApp('/admin-panel/transactions');

    expect(await screen.findByText('Duplicate entry correction')).toBeInTheDocument();
    expect(screen.getByText('Global Transactions Ledger')).toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText('REVERSAL')).toBeInTheDocument();

    queryClient.setQueryData(['adminValuations', { page: 1 }], VALUATIONS_PAYLOAD);
    queryClient.setQueryData(['adminActivityLogs', { page: 1 }], ACTIVITY_TIMELINE_PAYLOAD);
    queryClient.setQueryData(['adminInactiveUsers', { page: 1 }], INACTIVE_ONLY_PAYLOAD);

    (operationsApi.getTransactions as any).mockRejectedValueOnce(
      new ApiClientError('Administrator access denied.', 403)
    );
    (adminApi.getSession as any).mockRejectedValue(
      new ApiClientError('Administrator access denied.', 403)
    );

    fireEvent.change(screen.getByLabelText('Filter by reversal status'), {
      target: { value: 'true' },
    });

    await waitFor(() => {
      expect(queryClient.getQueryData(['adminValuations', { page: 1 }])).toBeUndefined();
      expect(queryClient.getQueryData(['adminActivityLogs', { page: 1 }])).toBeUndefined();
      expect(queryClient.getQueryData(['adminInactiveUsers', { page: 1 }])).toBeUndefined();
    });
  });
});
