import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthenticatedLayout } from './AuthenticatedLayout';
import { ThemeProvider } from '@/app/providers';
import * as authHooks from '@/features/authentication/hooks/useAuth';
import * as healthHooks from '@/shared/hooks/useHealth';

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useCurrentUser: vi.fn(),
  useLogout: vi.fn(),
}));

vi.mock('@/shared/hooks/useHealth', () => ({
  useHealthCheck: vi.fn(),
}));

const renderLayout = (initialRoute = '/dashboard') => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <Routes>
            <Route element={<AuthenticatedLayout />}>
              <Route path="/dashboard" element={<div>Dashboard Content</div>} />
              <Route path="/portfolios" element={<div>Portfolios Content</div>} />
              <Route path="/portfolios/new" element={<div>New Portfolio Content</div>} />
              <Route path="/investments/new" element={<div>Add Investment Content</div>} />
              <Route path="/settings/profile" element={<div>Profile Content</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
};

describe('AuthenticatedLayout', () => {
  it('renders sidebar navigation links and active page title', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: '123-uuid',
        full_name: 'Jane Doe',
        email: 'jane@example.com',
      },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: { status: 'healthy', database: 'connected' },
      isLoading: false,
      isError: false,
    });

    renderLayout('/dashboard');

    expect(screen.getAllByText(/portfolio manager/i)[0]).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
    expect(screen.queryByText('Dashboard Overview')).not.toBeInTheDocument();
    expect(screen.getAllByText('Portfolios')[0]).toBeInTheDocument();
    expect(screen.getAllByText('Analytics')[0]).toBeInTheDocument();
    expect(screen.getAllByText('Watchlist')[0]).toBeInTheDocument();
    expect(screen.getAllByText('Profile')[0]).toBeInTheDocument();
    expect(screen.getAllByText('Account')[0]).toBeInTheDocument();
    expect(screen.getByText('Dashboard Content')).toBeInTheDocument();
  });

  it('triggers logout when logout button is clicked', () => {
    const mockLogout = vi.fn();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: '123-uuid',
        full_name: 'Jane Doe',
        email: 'jane@example.com',
      },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({
      mutate: mockLogout,
      isPending: false,
    });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: { status: 'healthy', database: 'connected' },
      isLoading: false,
      isError: false,
    });

    renderLayout('/dashboard');

    const logoutButtons = screen.getAllByTitle('Log out');
    if (logoutButtons.length > 0) {
      fireEvent.click(logoutButtons[0]);
      expect(mockLogout).toHaveBeenCalled();
    }
  });

  it('displays DB: Checking... when health status is loading', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: 'Jane Doe', email: 'jane@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: null,
      isLoading: true,
      isError: false,
    });

    renderLayout('/dashboard');
    expect(screen.getAllByText('DB: Checking...')[0]).toBeInTheDocument();
  });

  it('displays DB: Unavailable when health check fails or reports disconnected', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: 'Jane Doe', email: 'jane@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: null,
      isLoading: false,
      isError: true,
    });

    renderLayout('/dashboard');
    expect(screen.getAllByText('DB: Unavailable')[0]).toBeInTheDocument();
  });

  it('keeps desktop sidebar fixed to viewport height and supports collapsing', () => {
    window.localStorage.clear();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: 'Jane Doe', email: 'jane@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: { status: 'healthy', database: 'connected' },
      isLoading: false,
      isError: false,
    });

    renderLayout('/dashboard');

    const desktopSidebar = screen.getByTestId('desktop-sidebar');
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'false');

    const collapseBtn = screen.getByRole('button', { name: 'Collapse sidebar' });
    expect(collapseBtn).toHaveAttribute('aria-expanded', 'true');
    fireEvent.click(collapseBtn);

    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'true');
    expect(window.localStorage.getItem('pm_sidebar_collapsed')).toBe('true');

    // Expand toggle remains in the exact same top-left header slot and re-opens the sidebar
    const expandBtn = screen.getByRole('button', { name: 'Expand sidebar' });
    expect(expandBtn).toHaveAttribute('aria-expanded', 'false');
    fireEvent.click(expandBtn);
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'false');
    expect(window.localStorage.getItem('pm_sidebar_collapsed')).toBe('false');

    // Ctrl+B keyboard shortcut toggles sidebar cleanly when not inside an input
    fireEvent.keyDown(window, { key: 'b', ctrlKey: true });
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'true');
    fireEvent.keyDown(window, { key: 'b', ctrlKey: true });
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'false');
  });

  it('opens and closes mobile drawer via button and Escape key and resolves sub-route titles', () => {
    window.localStorage.clear();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: '', email: 'fallback@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (healthHooks.useHealthCheck as any).mockReturnValue({
      data: { status: 'healthy', database: 'connected' },
      isLoading: false,
      isError: false,
    });

    renderLayout('/investments/new');
    expect(screen.getByRole('heading', { name: 'Add Investment' })).toBeInTheDocument();

    const mobileSidebar = screen.getByTestId('mobile-sidebar');
    expect(mobileSidebar).toHaveAttribute('data-open', 'false');
    expect(mobileSidebar).toHaveAttribute('aria-hidden', 'true');

    fireEvent.click(screen.getByRole('button', { name: 'Open sidebar' }));
    expect(mobileSidebar).toHaveAttribute('data-open', 'true');
    expect(mobileSidebar).toHaveAttribute('aria-hidden', 'false');

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(mobileSidebar).toHaveAttribute('data-open', 'false');
    expect(mobileSidebar).toHaveAttribute('aria-hidden', 'true');
  });
});
