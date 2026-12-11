import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { usersApi } from '../api/usersApi';
import { executeAdminQuery } from './useAdminSession';
import { AdminUserInvestment, PaginatedResponse } from '../types/adminUser';

export function useAdminUserInvestments(
  userId: string,
  params: { page?: number; category?: string; search?: string } = {},
  enabled = true
) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminUserInvestment>, ApiClientError | Error>({
    queryKey: ['adminUserInvestments', userId, params],
    queryFn: () => executeAdminQuery(queryClient, () => usersApi.getUserInvestments(userId, params)),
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
