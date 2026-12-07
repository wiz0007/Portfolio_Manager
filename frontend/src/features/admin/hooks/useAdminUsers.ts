import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { usersApi } from '../api/usersApi';
import { executeAdminQuery } from './useAdminSession';
import {
  AdminUserListItem,
  AdminUsersQueryParams,
  PaginatedResponse,
} from '../types/adminUser';

export const ADMIN_USERS_QUERY_KEY = 'adminUsers' as const;

export function useAdminUsers(params: AdminUsersQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminUserListItem>, ApiClientError | Error>({
    queryKey: [ADMIN_USERS_QUERY_KEY, params],
    queryFn: () => executeAdminQuery(queryClient, () => usersApi.getUsers(params)),
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.state.status === 'error' ? undefined : previousData,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}
