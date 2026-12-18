import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ProfilePage } from './ProfilePage';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useCurrentUser: vi.fn(),
  useUpdateProfile: vi.fn(),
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

describe('ProfilePage', () => {
  it('shows read-only profile fields first, then allows editing when Edit Profile is clicked', async () => {
    const mockUpdateProfile = vi.fn();
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: 'u-456',
        full_name: 'John Doe',
        email: 'john@example.com',
        preferred_currency: 'INR',
        location: 'Mumbai, India',
        bio: 'Equity investor',
        date_joined: '2026-01-01T00:00:00Z',
        is_email_verified: true,
        portfolios_count: 2,
        active_investments_count: 5,
      },
    });

    (authHooks.useUpdateProfile as any).mockReturnValue({
      mutate: mockUpdateProfile,
      isPending: false,
      error: null,
    });

    renderWithProviders(<ProfilePage />);

    // Default read-only mode displays details + activity snapshot and no form input yet
    expect(screen.getByText('Personal Details')).toBeInTheDocument();
    expect(screen.getAllByText('john@example.com').length).toBeGreaterThan(0);
    expect(screen.getByText('Mumbai, India')).toBeInTheDocument();
    expect(screen.getByText('Equity investor')).toBeInTheDocument();
    expect(screen.getByText('Portfolios Owned')).toBeInTheDocument();
    expect(screen.getByText('2')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /save changes/i })).not.toBeInTheDocument();

    // Click Edit Profile on the right to enter edit mode
    fireEvent.click(screen.getByRole('button', { name: /edit profile/i }));

    const nameInput = screen.getByLabelText(/full name/i);
    fireEvent.change(nameInput, { target: { value: 'Johnathan Doe' } });
    fireEvent.change(screen.getByLabelText(/preferred currency/i), { target: { value: 'USD' } });

    const saveButton = screen.getByRole('button', { name: /save changes/i });
    expect(saveButton).not.toBeDisabled();
    fireEvent.click(saveButton);

    await waitFor(() => {
      expect(mockUpdateProfile).toHaveBeenCalledWith(
        {
          full_name: 'Johnathan Doe',
          preferred_currency: 'USD',
          location: 'Mumbai, India',
          bio: 'Equity investor',
        },
        expect.anything()
      );
    });
  });

  it('rejects submissions with name less than 2 characters', async () => {
    (authHooks.useCurrentUser as any).mockReturnValue({
      data: {
        id: 'u-456',
        full_name: 'John Doe',
        email: 'john@example.com',
        date_joined: '2026-01-01T00:00:00Z',
      },
    });

    (authHooks.useUpdateProfile as any).mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      error: null,
    });

    renderWithProviders(<ProfilePage />);

    fireEvent.click(screen.getByRole('button', { name: /edit profile/i }));

    const nameInput = screen.getByLabelText(/full name/i);
    fireEvent.change(nameInput, { target: { value: 'J' } });

    const saveButton = screen.getByRole('button', { name: /save changes/i });
    fireEvent.click(saveButton);

    await waitFor(() => {
      expect(screen.getByText(/full name must be at least 2 characters/i)).toBeInTheDocument();
    });
  });
});
