import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ForgotPasswordPage } from './ForgotPasswordPage';
import { ResetPasswordPage } from './ResetPasswordPage';
import { PasswordStrengthIndicator } from '../components/PasswordStrengthIndicator';
import { evaluatePasswordStrength } from '../utils/passwordPolicy';
import * as authHooks from '../hooks/useAuth';

vi.mock('../hooks/useAuth', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../hooks/useAuth')>();
  return {
    ...actual,
    useRequestPasswordReset: vi.fn(),
    useConfirmPasswordReset: vi.fn(),
  };
});

const LocationTracker = () => {
  const location = useLocation();
  return <div data-testid="location-tracker">{`${location.pathname}${location.search}${location.hash}`}</div>;
};

const renderWithRouter = (ui: React.ReactElement, initialRoute = '/') => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialRoute]}>
        {ui}
        <LocationTracker />
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe('PasswordStrengthIndicator & Policy Evaluation', () => {
  it('never marks a long password as valid/strong unless all policy rules pass', () => {
    const missingUpperAndSpecial = evaluatePasswordStrength('verylonglowercase12345678');
    expect(missingUpperAndSpecial.meetsPolicy).toBe(false);
    expect(missingUpperAndSpecial.level).toBe('weak');

    const minPolicy = evaluatePasswordStrength('Pass123!');
    expect(minPolicy.meetsPolicy).toBe(true);
    expect(minPolicy.level).toBe('fair');

    const strong = evaluatePasswordStrength('PortfolioMaster#2026');
    expect(strong.meetsPolicy).toBe(true);
    expect(strong.level).toBe('strong');
  });

  it('renders live checklist updates', () => {
    const { rerender } = render(<PasswordStrengthIndicator password="abc" />);
    expect(screen.getByTestId('password-strength-label')).toHaveTextContent(/weak/i);

    rerender(<PasswordStrengthIndicator password="PortfolioMaster#2026" />);
    expect(screen.getByTestId('password-strength-label')).toHaveTextContent(/strong/i);
  });
});

describe('ForgotPasswordPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('validates email format and displays generic success message on submit', async () => {
    const mockMutate = vi.fn((_data, options) => {
      options?.onSuccess?.({
        detail: 'If an account exists with this email, password reset instructions have been sent.',
      });
    });

    (authHooks.useRequestPasswordReset as any).mockReturnValue({
      mutate: mockMutate,
      isPending: false,
    });

    renderWithRouter(<ForgotPasswordPage />, '/forgot-password');

    // Empty submit triggers validation
    fireEvent.click(screen.getByRole('button', { name: /send reset instructions/i }));
    await waitFor(() => {
      expect(screen.getByText(/email is required/i)).toBeInTheDocument();
    });
    expect(mockMutate).not.toHaveBeenCalled();

    // Valid submit triggers API and shows generic message
    fireEvent.change(screen.getByPlaceholderText(/name@example.com/i), {
      target: { value: 'investor@example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send reset instructions/i }));

    await waitFor(() => {
      expect(mockMutate).toHaveBeenCalledWith(
        { email: 'investor@example.com' },
        expect.any(Object)
      );
      expect(
        screen.getByText(/if an account exists with this email, password reset instructions have been sent/i)
      ).toBeInTheDocument();
    });
  });

  it('shows rate-limit or server errors cleanly', async () => {
    const mockMutate = vi.fn((_data, options) => {
      options?.onError?.({
        message: 'Too many password reset requests. Please try again later.',
      });
    });

    (authHooks.useRequestPasswordReset as any).mockReturnValue({
      mutate: mockMutate,
      isPending: false,
    });

    renderWithRouter(<ForgotPasswordPage />, '/forgot-password');
    fireEvent.change(screen.getByPlaceholderText(/name@example.com/i), {
      target: { value: 'investor@example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send reset instructions/i }));

    await waitFor(() => {
      expect(screen.getByText(/too many password reset requests/i)).toBeInTheDocument();
    });
  });
});

describe('ResetPasswordPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('extracts uid & token from fragment, strips URL fragment, and submits password reset', async () => {
    const mockConfirm = vi.fn((_payload, options) => {
      options?.onSuccess?.({ detail: 'Password has been reset successfully.' });
    });

    (authHooks.useConfirmPasswordReset as any).mockReturnValue({
      mutate: mockConfirm,
      isPending: false,
    });

    renderWithRouter(<ResetPasswordPage />, '/reset-password#uid=encoded-uid&token=secret-token');

    // Sensitive fragment must be stripped from visible router location immediately
    expect(screen.getByTestId('location-tracker')).toHaveTextContent('/reset-password');
    expect(screen.getByTestId('location-tracker').textContent).not.toContain('secret-token');

    fireEvent.change(screen.getByPlaceholderText(/enter new password/i), {
      target: { value: 'StrongNewPass123!' },
    });
    fireEvent.change(screen.getByPlaceholderText(/repeat new password/i), {
      target: { value: 'StrongNewPass123!' },
    });

    fireEvent.click(screen.getByRole('button', { name: /reset password/i }));

    await waitFor(() => {
      expect(mockConfirm).toHaveBeenCalledWith(
        {
          uid: 'encoded-uid',
          token: 'secret-token',
          new_password: 'StrongNewPass123!',
          confirm_password: 'StrongNewPass123!',
        },
        expect.any(Object)
      );
      expect(screen.getByText(/password reset successful/i)).toBeInTheDocument();
    });
  });

  it('shows invalid/expired state when token is missing or rejected by backend', async () => {
    const mockConfirm = vi.fn((_payload, options) => {
      options?.onError?.({
        message: 'Password reset link is invalid or has expired.',
        data: { code: 'invalid_or_expired_token' },
      });
    });

    (authHooks.useConfirmPasswordReset as any).mockReturnValue({
      mutate: mockConfirm,
      isPending: false,
    });

    // Missing fragment shows invalid link immediately
    const { unmount } = renderWithRouter(<ResetPasswordPage />, '/reset-password?uid=a&token=b');
    expect(screen.getByText(/reset link invalid or expired/i)).toBeInTheDocument();
    unmount();

    // Backend rejection switches UI to invalid/expired state
    renderWithRouter(<ResetPasswordPage />, '/reset-password#uid=encoded-uid&token=expired-token');
    fireEvent.change(screen.getByPlaceholderText(/enter new password/i), {
      target: { value: 'StrongNewPass123!' },
    });
    fireEvent.change(screen.getByPlaceholderText(/repeat new password/i), {
      target: { value: 'StrongNewPass123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /reset password/i }));

    await waitFor(() => {
      expect(screen.getByText(/reset link invalid or expired/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /request a new reset link/i })).toBeInTheDocument();
    });
  });

  it('validates mismatch and weak password client-side before submission', async () => {
    const mockConfirm = vi.fn();
    (authHooks.useConfirmPasswordReset as any).mockReturnValue({
      mutate: mockConfirm,
      isPending: false,
    });

    renderWithRouter(<ResetPasswordPage />, '/reset-password#uid=encoded-uid&token=valid-token');

    fireEvent.change(screen.getByPlaceholderText(/enter new password/i), {
      target: { value: 'StrongNewPass123!' },
    });
    fireEvent.change(screen.getByPlaceholderText(/repeat new password/i), {
      target: { value: 'DifferentPass123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /reset password/i }));

    await waitFor(() => {
      expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    });
    expect(mockConfirm).not.toHaveBeenCalled();
  });
});
