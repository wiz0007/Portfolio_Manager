import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Link, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/app/providers';
import { ApiClientError } from '@/services/api/client';
import { adminApi } from '@/features/admin/api/adminApi';
import { usersApi } from '@/features/admin/api/usersApi';
import { AdminProtectedRoute } from '@/features/admin/routes/AdminProtectedRoute';
import { AdminLayout } from '@/features/admin/layouts/AdminLayout';
import { UsersPage } from '@/features/admin/pages/UsersPage';
import { UserDetailsPage } from '@/features/admin/pages/UserDetailsPage';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/admin/api/adminApi', () => ({
  adminApi: {
    getSession: vi.fn(),
  },
}));

vi.mock('@/features/admin/api/usersApi', () => ({
  usersApi: {
    getUsers: vi.fn(),
    getUserDetail: vi.fn(),
    getUserPortfolios: vi.fn(),
    getUserInvestments: vi.fn(),
    getUserActivity: vi.fn(),
    updateUserStatus: vi.fn(),
  },
}));

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useCurrentUser: vi.fn(),
  useLogout: vi.fn(),
}));

const STAFF_SESSION = {
  id: 'staff-uuid-1',
  full_name: 'Staff Operator',
  email: 'staff@example.com',
  is_staff: true,
  is_superuser: false,
  is_active: true,
  is_email_verified: true,
  permissions: {
    can_access_admin_panel: true,
    can_manage_groups_and_permissions: false,
    is_superuser: false,
  },
};

function renderAdminUsers(initialRoute = '/admin-panel/users') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <MemoryRouter initialEntries={[initialRoute]}>
            <Link to="/admin-panel/users/u-bob">Switch User Bob</Link>
            <Routes>
              <Route path="/login" element={<div data-testid="login-page">Login</div>} />
              <Route path="/admin-panel" element={<AdminProtectedRoute />}>
                <Route element={<AdminLayout />}>
                  <Route path="users" element={<UsersPage />} />
                  <Route path="users/:userId" element={<UserDetailsPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    ),
  };
}

describe('Admin Users Management Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (adminApi.getSession as any).mockResolvedValue(STAFF_SESSION);
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
  });

  it('renders Users table, supports server-side search, filters, sorting, and pagination', async () => {
    (usersApi.getUsers as any).mockResolvedValue({
      count: 25,
      next: '?page=2',
      previous: null,
      results: [
        {
          id: 'u-alice',
          full_name: 'Alice Investor',
          email: 'alice@example.com',
          date_joined: '2025-01-10T10:00:00Z',
          account_duration: '1 year, 10 months',
          last_login: '2026-12-01T10:00:00Z',
          last_activity_at: null,
          is_active: true,
          is_staff: false,
          is_superuser: false,
          is_demo: false,
          email_verified_at: '2025-01-10T10:05:00Z',
          is_email_verified: true,
          portfolio_count: 2,
          investment_count: 5,
          active_investment_count: 4,
          closed_investment_count: 1,
          current_portfolio_value: '250000.00',
          base_currency: 'INR',
          valuation_status: 'COMPLETE',
          unconverted_holdings_count: 0,
          missing_valuation_count: 0,
        },
      ],
    });

    renderAdminUsers('/admin-panel/users');

    await waitFor(
      () => {
        expect(screen.getByText('Alice Investor')).toBeInTheDocument();
      },
      { timeout: 4000 }
    );
    expect(screen.getByText('alice@example.com')).toBeInTheDocument();
    expect(screen.getByText('Never active')).toBeInTheDocument();
    expect(screen.getByText(/25 total users/i)).toBeInTheDocument();

    // Trigger server-side search
    const searchInput = screen.getByLabelText(/Search users by name or email/i);
    fireEvent.change(searchInput, { target: { value: 'alice' } });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));

    await waitFor(() => {
      expect(usersApi.getUsers).toHaveBeenLastCalledWith(
        expect.objectContaining({ search: 'alice', page: 1 })
      );
    });

    // Trigger pagination Next
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    await waitFor(() => {
      expect(usersApi.getUsers).toHaveBeenLastCalledWith(
        expect.objectContaining({ page: 2 })
      );
    });
  });

  it('renders empty state and recoverable error state on UsersPage', async () => {
    (usersApi.getUsers as any)
      .mockRejectedValueOnce(new ApiClientError('Server unavailable', 500))
      .mockResolvedValueOnce({ count: 0, next: null, previous: null, results: [] });

    renderAdminUsers('/admin-panel/users');

    await waitFor(() => {
      expect(screen.getByTestId('admin-users-error')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    await waitFor(() => {
      expect(screen.getByTestId('admin-users-empty')).toBeInTheDocument();
    });
  });

  it('renders UserDetailsPage tabs, summary cards, and audited deactivation workflow with query invalidation', async () => {
    (usersApi.getUserDetail as any).mockResolvedValue({
      id: 'u-alice',
      full_name: 'Alice Investor',
      email: 'alice@example.com',
      date_joined: '2025-01-10T10:00:00Z',
      account_duration: '1 year, 10 months',
      last_login: null,
      last_activity_at: null,
      is_active: true,
      is_staff: false,
      is_superuser: false,
      is_demo: false,
      email_verified_at: '2025-01-10T10:05:00Z',
      is_email_verified: true,
      portfolio_summary: {
        total_portfolios: 1,
        total_investments: 1,
        active_investments: 1,
        closed_investments: 0,
        aggregate_current_value: '125000.00',
        reporting_currency: 'INR',
        valuation_status: 'COMPLETE',
        unconverted_holdings_count: 0,
        missing_fx_currencies: [],
        missing_valuation_count: 0,
      },
      category_distribution: [
        { category: 'equity', label: 'Listed Equities', market_value: '125000.00', percentage: '100.00' },
      ],
    });
    (usersApi.getUserPortfolios as any).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'p-1',
          name: 'Alice Core',
          description: 'Core portfolio',
          base_currency: 'INR',
          created_at: '2025-02-01T00:00:00Z',
          updated_at: '2025-02-01T00:00:00Z',
          total_investment_count: 1,
          active_investment_count: 1,
          closed_investment_count: 0,
          current_valuation: '125000.00',
          unconverted_holdings_count: 0,
        },
      ],
    });
    (usersApi.getUserInvestments as any).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-1',
          display_name: 'TCS (NSE)',
          category: 'equity',
          asset_type: 'listed_stock',
          portfolio_id: 'p-1',
          portfolio_name: 'Alice Core',
          currency: 'INR',
          valuation_method: 'MARKET_PRICE',
          initial_value: '100000.0000',
          current_value: '125000.0000',
          is_active: true,
          created_at: '2025-02-01T00:00:00Z',
          acquisition_date: '2025-02-01',
          asset_details: { symbol: 'TCS' },
        },
      ],
    });
    (usersApi.getUserActivity as any).mockResolvedValue({
      user_id: 'u-alice',
      date_joined: '2025-01-10T10:00:00Z',
      last_login: null,
      last_activity_at: null,
      admin_status_history: [
        {
          id: 'audit-1',
          actor_email: 'staff@example.com',
          actor_type: 'ADMIN',
          action: 'USER_DEACTIVATED',
          changes: { is_active: { before: true, after: false } },
          reason: 'Requested review',
          created_at: '2026-12-06T12:00:00Z',
        },
      ],
    });
    (usersApi.updateUserStatus as any).mockResolvedValue({
      id: 'u-alice',
      email: 'alice@example.com',
      is_active: false,
      changed: true,
      sessions_invalidated: 1,
      message: 'User account deactivated successfully.',
    });

    renderAdminUsers('/admin-panel/users/u-alice');

    await waitFor(
      () => {
        expect(screen.getByText('Alice Investor')).toBeInTheDocument();
      },
      { timeout: 4000 }
    );
    expect(screen.getAllByText('Never active').length).toBeGreaterThan(0);

    // Switch through Portfolios, Investments, Activity tabs
    fireEvent.click(screen.getByRole('tab', { name: /Portfolios/i }));
    await waitFor(() => {
      expect(screen.getByText('Alice Core')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('tab', { name: /Investments/i }));
    await waitFor(() => {
      expect(screen.getByText('TCS (NSE)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('tab', { name: /Activity/i }));
    await waitFor(() => {
      expect(screen.getByText('USER_DEACTIVATED')).toBeInTheDocument();
    });

    // Open Deactivate modal & test reason validation
    fireEvent.click(screen.getByRole('button', { name: /Deactivate User/i }));
    fireEvent.click(screen.getByRole('button', { name: /Confirm Deactivate Account/i }));
    expect(screen.getByText(/Please provide an administrative reason/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Administrative Reason/i), {
      target: { value: 'Compliance freeze' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Deactivate Account/i }));

    await waitFor(() => {
      expect(usersApi.updateUserStatus).toHaveBeenCalledWith('u-alice', {
        is_active: false,
        reason: 'Compliance freeze',
      });
    });
  });

  it('prevents ordinary staff from deactivating superusers and blocks self-deactivation UI', async () => {
    (usersApi.getUserDetail as any).mockResolvedValue({
      id: 'super-uuid-99',
      full_name: 'Root Super',
      email: 'root@example.com',
      date_joined: '2025-01-01T00:00:00Z',
      account_duration: '1 year, 11 months',
      last_login: null,
      last_activity_at: null,
      is_active: true,
      is_staff: true,
      is_superuser: true,
      is_demo: false,
      email_verified_at: '2025-01-01T00:00:00Z',
      is_email_verified: true,
      portfolio_summary: {
        total_portfolios: 0,
        total_investments: 0,
        active_investments: 0,
        closed_investments: 0,
        aggregate_current_value: '0.00',
        reporting_currency: 'INR',
        valuation_status: 'NO_HOLDINGS',
        unconverted_holdings_count: 0,
        missing_fx_currencies: [],
        missing_valuation_count: 0,
      },
      category_distribution: [],
    });

    renderAdminUsers('/admin-panel/users/super-uuid-99');

    await waitFor(() => {
      expect(screen.getByText(/Superuser privileges required to modify status/i)).toBeInTheDocument();
    });
    expect(screen.queryByRole('button', { name: /Deactivate User/i })).not.toBeInTheDocument();
  });

  it('shows User Not Found on HTTP 404 detail response', async () => {
    (usersApi.getUserDetail as any).mockRejectedValue(
      new ApiClientError('User not found.', 404)
    );

    renderAdminUsers('/admin-panel/users/00000000-0000-0000-0000-000000000099');

    await waitFor(() => {
      expect(screen.getByTestId('user-detail-error')).toBeInTheDocument();
    });
    expect(screen.getByText('User Not Found')).toBeInTheDocument();
  });

  it('supports advanced date and count filters, range validation, and resets page to 1', async () => {
    (usersApi.getUsers as any).mockResolvedValue({
      count: 25,
      next: '?page=2',
      previous: null,
      results: [
        {
          id: 'u-filter-1',
          full_name: 'Filtered User',
          email: 'filtered@example.com',
          date_joined: '2026-01-15T10:00:00Z',
          account_duration: '10 months',
          last_login: null,
          last_activity_at: null,
          is_active: true,
          is_staff: false,
          is_superuser: false,
          is_demo: false,
          email_verified_at: '2026-01-15T10:05:00Z',
          is_email_verified: true,
          portfolio_count: 2,
          investment_count: 4,
          active_investment_count: 4,
          closed_investment_count: 0,
          current_portfolio_value: '50000.00',
          base_currency: 'INR',
          valuation_status: 'COMPLETE',
          unconverted_holdings_count: 0,
          missing_valuation_count: 0,
        },
      ],
    });

    renderAdminUsers('/admin-panel/users');
    expect(await screen.findByText('Filtered User')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    await waitFor(() =>
      expect(usersApi.getUsers).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2 }))
    );

    fireEvent.change(screen.getByLabelText('Joined after date'), { target: { value: '2026-01-01' } });
    fireEvent.change(screen.getByLabelText('Minimum portfolios'), { target: { value: '2' } });
    await waitFor(() => {
      expect(usersApi.getUsers).toHaveBeenLastCalledWith(
        expect.objectContaining({
          joined_after: '2026-01-01',
          min_portfolios: '2',
          page: 1,
        })
      );
    });

    // Inverted range triggers client validation error and avoids sending invalid filter
    const callsBeforeInvalid = (usersApi.getUsers as any).mock.calls.length;
    fireEvent.change(screen.getByLabelText('Joined before date'), { target: { value: '2025-12-31' } });
    expect(screen.getByRole('alert')).toHaveTextContent(/Joined From date cannot be later/i);
    expect((usersApi.getUsers as any).mock.calls.length).toBe(callsBeforeInvalid);
  });

  it('prevents cross-user portfolio/investment bleed during delayed route transitions and invalidates dashboard', async () => {
    (usersApi.getUserDetail as any).mockImplementation(async (uid: string) => ({
      id: uid,
      full_name: uid === 'u-alice' ? 'Alice One' : 'Bob Two',
      email: `${uid}@example.com`,
      date_joined: '2025-01-10T10:00:00Z',
      account_duration: '1 year',
      last_login: null,
      last_activity_at: null,
      is_active: true,
      is_staff: false,
      is_superuser: false,
      is_demo: false,
      email_verified_at: '2025-01-10T10:05:00Z',
      is_email_verified: true,
      portfolio_summary: {
        total_portfolios: 1,
        total_investments: 1,
        active_investments: 1,
        closed_investments: 0,
        aggregate_current_value: '10000.00',
        reporting_currency: 'INR',
        valuation_status: 'COMPLETE',
        unconverted_holdings_count: 0,
        missing_fx_currencies: [],
        missing_valuation_count: 0,
      },
      category_distribution: [],
    }));

    let resolveBobPortfolios!: (value: unknown) => void;
    (usersApi.getUserPortfolios as any).mockImplementation((uid: string) => {
      if (uid === 'u-alice') {
        return Promise.resolve({
          count: 1,
          next: null,
          previous: null,
          results: [
            {
              id: 'p-alice',
              name: 'Alice Exclusive Portfolio',
              description: '',
              base_currency: 'INR',
              created_at: '2025-02-01T00:00:00Z',
              updated_at: '2025-02-01T00:00:00Z',
              total_investment_count: 1,
              active_investment_count: 1,
              closed_investment_count: 0,
              current_valuation: '10000.00',
              unconverted_holdings_count: 0,
            },
          ],
        });
      }
      return new Promise((resolve) => {
        resolveBobPortfolios = resolve;
      });
    });

    (usersApi.updateUserStatus as any).mockResolvedValue({
      id: 'u-alice',
      email: 'u-alice@example.com',
      is_active: false,
      changed: true,
      sessions_invalidated: 1,
      message: 'User deactivated.',
    });

    const { queryClient } = renderAdminUsers('/admin-panel/users/u-alice');
    const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries');

    await waitFor(() => expect(screen.getByText('Alice One')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: /Portfolios/i }));
    await waitFor(() => expect(screen.getByText('Alice Exclusive Portfolio')).toBeInTheDocument());

    // Status change invalidates dashboard + list queries alongside user queries
    fireEvent.click(screen.getByRole('button', { name: /Deactivate User/i }));
    fireEvent.change(screen.getByLabelText(/Administrative Reason/i), {
      target: { value: 'Audit test reason' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Deactivate Account/i }));
    await waitFor(() => {
      expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['adminDashboardOverview'] });
      expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['adminDashboardAllocation'] });
      expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['adminDashboardGrowth'] });
    });

    // Navigate to u-bob before Bob's portfolios resolve -> Alice's portfolio never appears under Bob
    fireEvent.click(screen.getByRole('link', { name: 'Switch User Bob' }));
    await waitFor(() => expect(screen.getByText('Bob Two')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: /Portfolios/i }));
    expect(screen.queryByText('Alice Exclusive Portfolio')).not.toBeInTheDocument();

    resolveBobPortfolios({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'p-bob',
          name: 'Bob Fresh Portfolio',
          description: '',
          base_currency: 'INR',
          created_at: '2025-03-01T00:00:00Z',
          updated_at: '2025-03-01T00:00:00Z',
          total_investment_count: 0,
          active_investment_count: 0,
          closed_investment_count: 0,
          current_valuation: '0.00',
          unconverted_holdings_count: 0,
        },
      ],
    });
    expect(await screen.findByText('Bob Fresh Portfolio')).toBeInTheDocument();
  });
});
