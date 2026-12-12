import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { usersApi } from '../api/usersApi';
import { executeAdminQuery } from './useAdminSession';
import { AdminUserPortfolio, PaginatedResponse } from '../types/adminUser';

export function useAdminUserPortfolios(
  userId: string,
  params: { page?: number; search?: string; ordering?: string } = {},
  enabled = true
) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminUserPortfolio>, ApiClientError | Error>({
    queryKey: ['adminUserPortfolios', userId, params],
    queryFn: () => executeAdminQuery(queryClient, () => usersApi.getUserPortfolios(userId, params)),
    enabled: Boolean(userId) && enabled,
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.queryKey?.[1] === userId && previousQuery?.state.status !== 'error'
        ? previousData
        : undefined,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}
