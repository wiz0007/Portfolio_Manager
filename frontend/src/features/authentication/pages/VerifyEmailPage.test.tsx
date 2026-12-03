import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { VerifyEmailPage } from './VerifyEmailPage';
import * as authHooks from '../hooks/useAuth';

vi.mock('../hooks/useAuth', () => ({
  useVerifyEmail: vi.fn(),
  useResendVerification: vi.fn(),
  useCurrentUser: vi.fn(),
}));

const LocationDisplay = () => {
  const location = useLocation();
  return <div data-testid="router-location">{`${location.pathname}${location.search}${location.hash}`}</div>;
};

const renderWithProviders = (initialRoute = '/verify-email#token=valid-token') => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <VerifyEmailPage />
        <LocationDisplay />
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe('VerifyEmailPage', () => {
  it('reads token from URL fragment, submits it, and strips it from the URL', () => {
    const mockVerify = vi.fn();
    (authHooks.useVerifyEmail as any).mockReturnValue({
      mutate: mockVerify,
      isPending: true,
    });
    (authHooks.useResendVerification as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: null,
    });

    renderWithProviders('/verify-email#token=my-secret-token');

    expect(mockVerify).toHaveBeenCalledTimes(1);
    expect(mockVerify).toHaveBeenCalledWith(
      { token: 'my-secret-token' },
      expect.any(Object)
    );
    expect(screen.getByTestId('router-location')).toHaveTextContent('/verify-email');
    expect(screen.getByTestId('router-location').textContent).not.toContain('my-secret-token');
    expect(screen.getByText(/verifying your email.../i)).toBeInTheDocument();
  });

  it('ignores tokens supplied via query string and shows invalid state', () => {
    const mockVerify = vi.fn();
    (authHooks.useVerifyEmail as any).mockReturnValue({
      mutate: mockVerify,
      isPending: false,
    });
    (authHooks.useResendVerification as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: null,
    });

    renderWithProviders('/verify-email?token=legacy-query-token');

    expect(mockVerify).not.toHaveBeenCalled();
    expect(screen.getByText(/invalid verification link/i)).toBeInTheDocument();
  });

  it('shows invalid state when token is missing', () => {
    (authHooks.useVerifyEmail as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (authHooks.useResendVerification as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: null,
    });

    renderWithProviders('/verify-email');

    expect(screen.getByText(/invalid verification link/i)).toBeInTheDocument();
  });
});
