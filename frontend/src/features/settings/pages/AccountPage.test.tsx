import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AccountPage } from './AccountPage';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useCurrentUser: vi.fn(),
  useLogout: vi.fn(),
  useResendVerification: vi.fn(),
  useRequestAccountDeletion: vi.fn(),
  useCancelAccountDeletion: vi.fn(),
  useChangePassword: vi.fn(),
  useRevokeOtherSessions: vi.fn(),
}));

const renderWithProviders = (ui: React.ReactElement) => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>{ui}</BrowserRouter>
    </QueryClientProvider>
  );
};

describe('AccountPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (authHooks.useResendVerification as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (authHooks.useRequestAccountDeletion as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (authHooks.useCancelAccountDeletion as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (authHooks.useChangePassword as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (authHooks.useRevokeOtherSessions as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
  });

  it('displays verified account status, security controls, and Danger Zone deletion modal requiring "delete"', () => {
    const mockLogout = vi.fn();
    const mockRequestDeletion = vi.fn();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: 'u-789',
        full_name: 'Alice Smith',
        email: 'alice@example.com',
        is_active: true,
        is_email_verified: true,
      },
    });
    (authHooks.useLogout as any).mockReturnValue({ mutate: mockLogout, isPending: false });
    (authHooks.useRequestAccountDeletion as any).mockReturnValue({
      mutate: mockRequestDeletion,
      isPending: false,
    });

    renderWithProviders(<AccountPage />);

    expect(screen.getByText('Account Status')).toBeInTheDocument();
    expect(screen.getByText('alice@example.com')).toBeInTheDocument();
    expect(screen.getByText('Verified')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
    expect(screen.getByText('Danger Zone')).toBeInTheDocument();

    // Open Delete Account dialog
    fireEvent.click(screen.getByRole('button', { name: /delete account/i }));
    const confirmBtn = screen.getByRole('button', { name: /confirm delete account/i });
    expect(confirmBtn).toBeDisabled();

    const confirmInput = screen.getByLabelText(/type delete to confirm/i);
    fireEvent.change(confirmInput, { target: { value: 'wrong' } });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(confirmInput, { target: { value: 'delete' } });
    expect(confirmBtn).not.toBeDisabled();
    fireEvent.click(confirmBtn);

    expect(mockRequestDeletion).toHaveBeenCalledWith('delete', expect.anything());

    // Sign Out button still triggers logout
    fireEvent.click(screen.getByRole('button', { name: /^sign out$/i }));
    expect(mockLogout).toHaveBeenCalled();
  });

  it('displays 24-hour cooldown state and Undo Deletion button when deletion is scheduled', () => {
    const mockCancel = vi.fn();
    const futureIso = new Date(Date.now() + 20 * 60 * 60 * 1000).toISOString();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: 'u-789',
        full_name: 'Alice Smith',
        email: 'alice@example.com',
        is_active: true,
        is_email_verified: true,
        deletion_requested_at: new Date().toISOString(),
        deletion_scheduled_for: futureIso,
      },
    });
    (authHooks.useCancelAccountDeletion as any).mockReturnValue({
      mutate: mockCancel,
      isPending: false,
    });

    renderWithProviders(<AccountPage />);

    expect(screen.getByText(/24-Hour Cooldown Active/i)).toBeInTheDocument();
    const undoBtn = screen.getByRole('button', { name: /undo deletion/i });
    fireEvent.click(undoBtn);
    expect(mockCancel).toHaveBeenCalled();
  });

  it('displays unverified status and allows resending verification link', () => {
    const mockResend = vi.fn();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: 'u-789',
        full_name: 'Bob Unverified',
        email: 'bob@example.com',
        is_active: true,
        is_email_verified: false,
      },
    });
    (authHooks.useResendVerification as any).mockReturnValue({
      mutate: mockResend,
      isPending: false,
    });

    renderWithProviders(<AccountPage />);

    expect(screen.getByText('Unverified')).toBeInTheDocument();
    const resendBtn = screen.getByRole('button', { name: /resend verification link/i });
    fireEvent.click(resendBtn);
    expect(mockResend).toHaveBeenCalled();
  });
});
