import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/app/providers';
import { ApiClientError } from '@/services/api/client';
import { adminApi } from '@/features/admin/api/adminApi';
import { AdminProtectedRoute } from '@/features/admin/routes/AdminProtectedRoute';
import { AdminLayout } from '@/features/admin/layouts/AdminLayout';
import { AdminDashboardPage } from '@/features/admin/pages/AdminDashboardPage';
import { ProtectedRoute } from '@/app/layouts/ProtectedRoute';
import { AuthenticatedLayout } from '@/app/layouts/AuthenticatedLayout';
import * as authHooks from '@/features/authentication/hooks/useAuth';
import * as healthHooks from '@/shared/hooks/useHealth';

vi.mock('@/features/admin/api/adminApi', () => ({
  adminApi: {
    getSession: vi.fn(),
  },
}));

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useCurrentUser: vi.fn(),
  useLogout: vi.fn(),
}));

vi.mock('@/shared/hooks/useHealth', () => ({
  useHealthCheck: vi.fn(),
}));

function renderAdminApp(initialRoute = '/admin-panel/dashboard') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <Routes>
            <Route path="/login" element={<div data-testid="login-page">Login Page</div>} />
            <Route element={<ProtectedRoute />}>
              <Route element={<AuthenticatedLayout />}>
                <Route path="/dashboard" element={<div data-testid="customer-dashboard">Customer App</div>} />
              </Route>
            </Route>
            <Route path="/admin-panel" element={<AdminProtectedRoute />}>
              <Route element={<AdminLayout />}>
                <Route path="dashboard" element={<AdminDashboardPage />} />
              </Route>
            </Route>
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe('Admin Route Protection & Layout Separation', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (authHooks.useLogout as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: null,
      isLoading: false,
    });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: { status: 'healthy', database: 'connected' },
      isLoading: false,
      isError: false,
    });
  });

  it('shows loading state while verifying session without flashing admin content or redirecting', () => {
    (adminApi.getSession as any).mockReturnValue(new Promise(() => {}));

    renderAdminApp('/admin-panel/dashboard');

    expect(screen.getByTestId('admin-auth-loading')).toBeInTheDocument();
    expect(screen.queryByTestId('admin-layout')).not.toBeInTheDocument();
    expect(screen.queryByTestId('login-page')).not.toBeInTheDocument();
  });

  it('redirects HTTP 401 unauthenticated session to /login', async () => {
    (adminApi.getSession as any).mockRejectedValue(
      new ApiClientError('Authentication credentials were not provided.', 401)
    );

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('login-page')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('admin-layout')).not.toBeInTheDocument();
  });

  it('renders access-denied screen (distinct from 401 redirect) for HTTP 403 non-staff user', async () => {
    (adminApi.getSession as any).mockRejectedValue(
      new ApiClientError('Administrator privileges are required.', 403)
    );

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('admin-access-denied')).toBeInTheDocument();
    });
    expect(screen.getByText(/Administrator privileges are required/i)).toBeInTheDocument();
    expect(screen.queryByTestId('login-page')).not.toBeInTheDocument();
    expect(screen.queryByTestId('admin-layout')).not.toBeInTheDocument();
  });

  it('denies access even if API payload reports inactive or non-staff user', async () => {
    (adminApi.getSession as any).mockResolvedValue({
      id: 'u-inactive',
      full_name: 'Inactive Staff',
      email: 'inactive@example.com',
      is_staff: true,
      is_superuser: false,
      is_active: false,
      is_email_verified: true,
      permissions: {
        can_access_admin_panel: false,
        can_manage_groups_and_permissions: false,
        is_superuser: false,
      },
    });

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('admin-access-denied')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('admin-layout')).not.toBeInTheDocument();
  });

  it('renders recoverable error state for HTTP 500 server failures without redirecting to login', async () => {
    (adminApi.getSession as any).mockRejectedValue(
      new ApiClientError('Internal Server Error (500)', 500)
    );

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('admin-error-page')).toBeInTheDocument();
    });
    expect(screen.getByText(/Administrative Service Unavailable/i)).toBeInTheDocument();
    expect(screen.queryByTestId('login-page')).not.toBeInTheDocument();
  });

  it('renders retryable network error screen and retries verification cleanly', async () => {
    (adminApi.getSession as any)
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce({
        id: 'staff-1',
        full_name: 'Staff Admin',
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
      });

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('admin-error-page')).toBeInTheDocument();
    });
    expect(screen.getByText(/Unable to Verify Admin Session/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Retry Verification/i }));

    await waitFor(() => {
      expect(screen.getByTestId('admin-layout')).toBeInTheDocument();
    });
  });

  it('renders AdminLayout and Sprint 1 dashboard for authorized staff and marks unimplemented nav as disabled', async () => {
    (adminApi.getSession as any).mockResolvedValue({
      id: 'staff-1',
      full_name: 'Priya Staff',
      email: 'priya.staff@example.com',
      is_staff: true,
      is_superuser: false,
      is_active: true,
      is_email_verified: true,
      permissions: {
        can_access_admin_panel: true,
        can_manage_groups_and_permissions: false,
        is_superuser: false,
      },
    });

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('admin-layout')).toBeInTheDocument();
    });

    expect(screen.getByText('Administrative Foundation Active')).toBeInTheDocument();
    expect(screen.getAllByText('Priya Staff').length).toBeGreaterThan(0);
    expect(screen.getByText('Staff Admin')).toBeInTheDocument();

    // Users, Portfolios, and Investments links are enabled in Sprint 3; Sprint 4 links remain disabled
    expect(screen.getAllByRole('link', { name: /Users/i })[0]).toHaveAttribute('href', '/admin-panel/users');
    expect(screen.getAllByRole('link', { name: /Portfolios/i })[0]).toHaveAttribute('href', '/admin-panel/portfolios');
    expect(screen.getAllByRole('link', { name: /Investments/i })[0]).toHaveAttribute('href', '/admin-panel/investments');
    for (const label of ['Valuations', 'Transactions', 'Activity Logs']) {
      const btn = screen.getAllByRole('button', { name: new RegExp(label, 'i') })[0];
      expect(btn).toBeDisabled();
    }
  });

  it('allows active superusers and displays Superuser badge', async () => {
    (adminApi.getSession as any).mockResolvedValue({
      id: 'super-1',
      full_name: 'Root Admin',
      email: 'root@example.com',
      is_staff: true,
      is_superuser: true,
      is_active: true,
      is_email_verified: true,
      permissions: {
        can_access_admin_panel: true,
        can_manage_groups_and_permissions: true,
        is_superuser: true,
      },
    });

    renderAdminApp('/admin-panel/dashboard');

    await waitFor(() => {
      expect(screen.getByTestId('admin-layout')).toBeInTheDocument();
    });
    expect(screen.getAllByText('Superuser').length).toBeGreaterThan(0);
  });

  it('keeps customer routes intact inside AuthenticatedLayout separate from AdminLayout', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: 'cust-1',
        full_name: 'Customer User',
        email: 'customer@example.com',
      },
      isLoading: false,
    });

    renderAdminApp('/dashboard');

    expect(screen.getByTestId('customer-dashboard')).toBeInTheDocument();
    expect(screen.queryByTestId('admin-layout')).not.toBeInTheDocument();
    expect(adminApi.getSession).not.toHaveBeenCalled();
  });

  it('evicts cached admin customer queries immediately when session verification returns 401/403', async () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    queryClient.setQueryData(['adminUsers', { page: 1 }], { count: 1, results: [{ id: 'u1', email: 'secret@example.com' }] });
    queryClient.setQueryData(['adminUserDetail', 'u1'], { id: 'u1', email: 'secret@example.com' });

    (adminApi.getSession as any).mockRejectedValue(
      new ApiClientError('Administrator access is not permitted.', 403)
    );

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <MemoryRouter initialEntries={['/admin-panel/dashboard']}>
            <Routes>
              <Route path="/admin-panel" element={<AdminProtectedRoute />}>
                <Route element={<AdminLayout />}>
                  <Route path="dashboard" element={<AdminDashboardPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('admin-access-denied')).toBeInTheDocument();
    });
    expect(queryClient.getQueryData(['adminUsers', { page: 1 }])).toBeUndefined();
    expect(queryClient.getQueryData(['adminUserDetail', 'u1'])).toBeUndefined();
  });
});
