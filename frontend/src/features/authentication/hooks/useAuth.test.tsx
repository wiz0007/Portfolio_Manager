import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AUTH_USER_QUERY_KEY, useLogin, useRegister, useCurrentUser } from './useAuth';
import { authService } from '../services/authService';
import { ApiClientError } from '@/services/api/client';

describe('useAuth cross-user cache isolation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  const makeWrapper = (queryClient: QueryClient) =>
    function Wrapper({ children }: { children: React.ReactNode }) {
      return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
    };

  it('evicts prior user cached dashboard, portfolio, and analytics data on login', async () => {
    const queryClient = new QueryClient();
    queryClient.setQueryData(AUTH_USER_QUERY_KEY, { id: 'user-a', email: 'a@example.com' });
    queryClient.setQueryData(['dashboardOverview'], { total_value: 999999 });
    queryClient.setQueryData(['portfolios'], [{ id: 'p-a', name: 'Secret A Portfolio' }]);
    queryClient.setQueryData(['analytics', 'overview'], { net_worth: 999999 });

    vi.spyOn(authService, 'login').mockResolvedValue({
      message: 'ok',
      user: {
        id: 'user-b',
        email: 'b@example.com',
        full_name: 'User B',
        preferred_currency: 'INR',
        location: '',
        bio: '',
        is_active: true,
        is_email_verified: true,
        email_verified_at: '2026-01-01T00:00:00Z',
        date_joined: '2026-01-01T00:00:00Z',
        last_login: null,
        last_activity_at: null,
        deletion_requested_at: null,
        deletion_scheduled_for: null,
        portfolios_count: 0,
        active_investments_count: 0,
      },
    });

    const { result } = renderHook(() => useLogin(), { wrapper: makeWrapper(queryClient) });
    await act(async () => {
      await result.current.mutateAsync({ email: 'b@example.com', password: 'Password123!' });
    });

    expect(queryClient.getQueryData(AUTH_USER_QUERY_KEY)).toMatchObject({ id: 'user-b' });
    expect(queryClient.getQueryData(['dashboardOverview'])).toBeUndefined();
    expect(queryClient.getQueryData(['portfolios'])).toBeUndefined();
    expect(queryClient.getQueryData(['analytics', 'overview'])).toBeUndefined();
  });

  it('evicts prior cached queries on register', async () => {
    const queryClient = new QueryClient();
    queryClient.setQueryData(['portfolios'], [{ id: 'p-stale' }]);

    vi.spyOn(authService, 'register').mockResolvedValue({
      message: 'ok',
      user: {
        id: 'user-c',
        email: 'c@example.com',
        full_name: 'User C',
        preferred_currency: 'INR',
        location: '',
        bio: '',
        is_active: true,
        is_email_verified: false,
        email_verified_at: null,
        date_joined: '2026-01-01T00:00:00Z',
        last_login: null,
        last_activity_at: null,
        deletion_requested_at: null,
        deletion_scheduled_for: null,
        portfolios_count: 0,
        active_investments_count: 0,
      },
    });

    const { result } = renderHook(() => useRegister(), { wrapper: makeWrapper(queryClient) });
    await act(async () => {
      await result.current.mutateAsync({
        full_name: 'User C',
        email: 'c@example.com',
        password: 'Password123!',
        password_confirmation: 'Password123!',
      });
    });

    expect(queryClient.getQueryData(['portfolios'])).toBeUndefined();
    expect(queryClient.getQueryData(AUTH_USER_QUERY_KEY)).toMatchObject({ id: 'user-c' });
  });

  it('evicts private queries while keeping public market caches on 401 session expiry', async () => {
    const queryClient = new QueryClient();
    queryClient.setQueryData(AUTH_USER_QUERY_KEY, { id: 'user-a', email: 'a@example.com' });
    queryClient.setQueryData(['portfolios'], [{ id: 'p-a' }]);
    queryClient.setQueryData(['market-data', 'overview'], { indices: [] });

    const spy = vi.spyOn(authService, 'getCurrentUser').mockRejectedValue(
      new ApiClientError('Unauthorized', 401)
    );

    const { result } = renderHook(
      () => {
        const query = useCurrentUser();
        return { data: query.data, error: query.error, refetch: query.refetch };
      },
      { wrapper: makeWrapper(queryClient) }
    );
    let refetchRes: Awaited<ReturnType<typeof result.current.refetch>> | undefined;
    await act(async () => {
      refetchRes = await result.current.refetch();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(spy).toHaveBeenCalledTimes(1);
    expect(refetchRes?.error).toBeNull();
    expect(refetchRes?.data).toBeNull();
    await vi.waitFor(() => {
      expect(result.current.data).toBeNull();
    });
    expect(queryClient.getQueryData(['portfolios'])).toBeUndefined();
    expect(queryClient.getQueryData(['market-data', 'overview'])).toEqual({ indices: [] });
  });
});
