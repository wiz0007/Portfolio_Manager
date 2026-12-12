import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { usersApi } from '../api/usersApi';
import {
  ADMIN_SESSION_QUERY_KEY,
  clearAdminSensitiveQueries,
  executeAdminQuery,
  invalidateAdminDashboardQueries,
  isAuthFailure,
} from './useAdminSession';
import { ADMIN_USERS_QUERY_KEY } from './useAdminUsers';
import {
  AdminUserActivityResponse,
  AdminUserDetail,
  UpdateUserStatusPayload,
  UpdateUserStatusResponse,
} from '../types/adminUser';

export function useAdminUserDetails(userId: string) {
  const queryClient = useQueryClient();

  return useQuery<AdminUserDetail, ApiClientError | Error>({
    queryKey: ['adminUserDetail', userId],
    queryFn: () => executeAdminQuery(queryClient, () => usersApi.getUserDetail(userId)),
    enabled: Boolean(userId),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminUserActivity(userId: string, enabled = true) {
  const queryClient = useQueryClient();

  return useQuery<AdminUserActivityResponse, ApiClientError | Error>({
    queryKey: ['adminUserActivity', userId],
    queryFn: () => executeAdminQuery(queryClient, () => usersApi.getUserActivity(userId)),
    enabled: Boolean(userId) && enabled,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useUpdateAdminUserStatus(userId: string) {
  const queryClient = useQueryClient();

  return useMutation<UpdateUserStatusResponse, ApiClientError | Error, UpdateUserStatusPayload>({
    mutationFn: (payload) => usersApi.updateUserStatus(userId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [ADMIN_USERS_QUERY_KEY] });
      queryClient.invalidateQueries({ queryKey: ['adminUserDetail', userId] });
      queryClient.invalidateQueries({ queryKey: ['adminUserActivity', userId] });
      queryClient.invalidateQueries({ queryKey: ['adminPortfolios'] });
      queryClient.invalidateQueries({ queryKey: ['adminInvestments'] });
      invalidateAdminDashboardQueries(queryClient);
      queryClient.invalidateQueries({ queryKey: ADMIN_SESSION_QUERY_KEY });
    },
    onError: (err) => {
      if (isAuthFailure(err)) {
        clearAdminSensitiveQueries(queryClient);
        queryClient.invalidateQueries({ queryKey: ADMIN_SESSION_QUERY_KEY });
      }
    },
  });
}
