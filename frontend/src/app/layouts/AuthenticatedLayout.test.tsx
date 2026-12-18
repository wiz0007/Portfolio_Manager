import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthenticatedLayout } from './AuthenticatedLayout';
import { ThemeProvider } from '@/app/providers';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useCurrentUser: vi.fn(),
  useLogout: vi.fn(),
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
              <Route path="/analytics" element={<div>Analytics Content</div>} />
              <Route path="/investments/new" element={<div>Add Investment Content</div>} />
              <Route path="/settings/profile" element={<div>Profile Content</div>} />
              <Route path="/settings/account" element={<div>Account Content</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
};

describe('AuthenticatedLayout', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('renders sidebar navigation links, active page title, and omits DB status noise and desktop menu button', () => {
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

    renderLayout('/dashboard');

    expect(screen.getAllByText(/portfolio manager/i)[0]).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
    expect(screen.queryByText('Dashboard Overview')).not.toBeInTheDocument();
    expect(screen.queryByText(/DB: Connected/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /collapse sidebar/i })).not.toBeInTheDocument();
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

    renderLayout('/dashboard');

    const logoutButtons = screen.getAllByTitle('Log out');
    if (logoutButtons.length > 0) {
      fireEvent.click(logoutButtons[0]);
      expect(mockLogout).toHaveBeenCalled();
    }
  });

  it('supports resizing and collapsing the desktop sidebar via edge handle and Ctrl+B', () => {
    if (typeof window.PointerEvent === 'undefined') {
      class MockPointerEvent extends MouseEvent {
        pointerId: number;
        pointerType: string;
        constructor(type: string, params: PointerEventInit = {}) {
          super(type, params);
          this.pointerId = params.pointerId ?? 1;
          this.pointerType = params.pointerType ?? 'mouse';
        }
      }
      window.PointerEvent = MockPointerEvent as unknown as typeof PointerEvent;
    }

    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: 'Jane Doe', email: 'jane@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });

    renderLayout('/dashboard');

    const desktopSidebar = screen.getByTestId('desktop-sidebar');
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'false');
    expect(desktopSidebar).toHaveStyle({ width: '248px' });

    const resizeHandle = screen.getByRole('separator', { name: 'Resize sidebar' });

    // Double-clicking the resize handle toggles collapsed rail
    fireEvent.doubleClick(resizeHandle);
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'true');
    expect(desktopSidebar).toHaveStyle({ width: '72px' });
    expect(window.localStorage.getItem('pm_sidebar_collapsed')).toBe('true');

    // Keyboard ArrowRight expands from collapsed rail and widens cleanly
    fireEvent.keyDown(resizeHandle, { key: 'ArrowRight' });
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'false');
    expect(desktopSidebar).toHaveStyle({ width: '188px' });

    // Pointer drag widens within clamped bounds and persists width
    fireEvent.pointerDown(resizeHandle, { button: 0, pointerType: 'mouse', clientX: 188 });
    fireEvent.pointerMove(window, { clientX: 290 });
    fireEvent.pointerUp(window, { clientX: 290 });
    expect(desktopSidebar).toHaveStyle({ width: '290px' });
    expect(window.localStorage.getItem('pm_sidebar_width')).toBe('290');

    // Ctrl+B keyboard shortcut collapses and restores cleanly when not inside an input
    fireEvent.keyDown(window, { key: 'b', ctrlKey: true });
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'true');
    fireEvent.keyDown(window, { key: 'b', ctrlKey: true });
    expect(desktopSidebar).toHaveAttribute('data-collapsed', 'false');
    expect(desktopSidebar).toHaveStyle({ width: '290px' });
  });

  it('opens and closes mobile drawer via button and Escape key and resolves sub-route titles', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: '', email: 'fallback@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });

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

  it('renders Analytics header without redundant suffix', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: 'Jane Doe', email: 'jane@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });

    renderLayout('/analytics');

    expect(screen.getByRole('heading', { name: 'Analytics' })).toBeInTheDocument();
    expect(screen.queryByText('Analytics & Insights')).not.toBeInTheDocument();
  });

  it('renders Profile and Account headers without redundant Settings suffix', () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: { id: '123-uuid', full_name: 'Jane Doe', email: 'jane@example.com' },
      isLoading: false,
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });

    renderLayout('/settings/profile');
    expect(screen.getByRole('heading', { name: 'Profile' })).toBeInTheDocument();
    expect(screen.queryByText('Profile Settings')).not.toBeInTheDocument();

    renderLayout('/settings/account');
    expect(screen.getByRole('heading', { name: 'Account' })).toBeInTheDocument();
    expect(screen.queryByText('Account Settings')).not.toBeInTheDocument();
  });
});
