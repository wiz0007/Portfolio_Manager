import { QueryClient, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { adminApi } from '../api/adminApi';
import { AdminSession } from '../types/admin';

export const ADMIN_SESSION_QUERY_KEY = ['adminSession'] as const;

export const ADMIN_DASHBOARD_QUERY_KEYS = [
  'adminDashboardOverview',
  'adminDashboardAllocation',
  'adminDashboardGrowth',
] as const;

export const ADMIN_SENSITIVE_QUERY_KEYS = [
  'adminUsers',
  'adminUserDetail',
  'adminUserActivity',
  'adminUserPortfolios',
  'adminUserInvestments',
  'adminPortfolios',
  'adminPortfolioDetail',
  'adminPortfolioInvestments',
  'adminInvestments',
  'adminInvestmentDetail',
  'adminInvestmentTransactions',
  'adminInvestmentValuations',
  'adminAssetBreakdown',
  'adminValuations',
  'adminTransactions',
  'adminActivityLogs',
  'adminInactiveUsers',
  ...ADMIN_DASHBOARD_QUERY_KEYS,
  'adminDashboardMarketData',
] as const;

export function invalidateAdminDashboardQueries(queryClient: QueryClient): void {
  for (const key of ADMIN_DASHBOARD_QUERY_KEYS) {
    queryClient.invalidateQueries({ queryKey: [key] });
  }
}

export function isAuthFailure(error: unknown): boolean {
  return error instanceof ApiClientError && (error.status === 401 || error.status === 403);
}

export function clearAdminSensitiveQueries(queryClient: QueryClient): void {
  for (const key of ADMIN_SENSITIVE_QUERY_KEYS) {
    queryClient.removeQueries({ queryKey: [key] });
  }
}

export async function executeAdminQuery<T>(queryClient: QueryClient, fn: () => Promise<T>): Promise<T> {
  try {
    return await fn();
  } catch (err) {
    if (isAuthFailure(err)) {
      clearAdminSensitiveQueries(queryClient);
      queryClient.invalidateQueries({ queryKey: ADMIN_SESSION_QUERY_KEY });
    }
    throw err;
  }
}

export function useAdminSession() {
  const queryClient = useQueryClient();

  return useQuery<AdminSession, ApiClientError | Error>({
    queryKey: ADMIN_SESSION_QUERY_KEY,
    queryFn: async () => {
      try {
        const session = await adminApi.getSession();
        if (!session?.is_active || !session?.is_staff) {
          clearAdminSensitiveQueries(queryClient);
        }
        return session;
      } catch (err) {
        if (isAuthFailure(err)) {
          clearAdminSensitiveQueries(queryClient);
        }
        throw err;
      }
    },
    retry: false,
    staleTime: 10 * 1000,
    gcTime: 30 * 1000,
    refetchInterval: 30 * 1000,
    refetchOnWindowFocus: true,
    refetchOnMount: 'always',
  });
}
