import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { operationsApi } from '../api/operationsApi';
import { executeAdminQuery } from './useAdminSession';
import {
  AdminActivityLogsQueryParams,
  AdminActivityLogsResponse,
  AdminGlobalTransaction,
  AdminGlobalValuation,
  AdminPaginatedResponse,
  AdminTransactionsQueryParams,
  AdminUserInactivityQueryParams,
  AdminUserInactivityResponse,
  AdminValuationsQueryParams,
} from '../types/adminOperations';

export function useAdminValuations(params: AdminValuationsQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<AdminPaginatedResponse<AdminGlobalValuation>, ApiClientError | Error>({
    queryKey: ['adminValuations', params],
    queryFn: () => executeAdminQuery(queryClient, () => operationsApi.getValuations(params)),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminTransactions(params: AdminTransactionsQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<AdminPaginatedResponse<AdminGlobalTransaction>, ApiClientError | Error>({
    queryKey: ['adminTransactions', params],
    queryFn: () => executeAdminQuery(queryClient, () => operationsApi.getTransactions(params)),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminActivityLogs(
  params: AdminActivityLogsQueryParams,
  enabled = true
) {
  const queryClient = useQueryClient();

  return useQuery<AdminActivityLogsResponse, ApiClientError | Error>({
    queryKey: ['adminActivityLogs', params],
    queryFn: () => executeAdminQuery(queryClient, () => operationsApi.getActivityLogs(params)),
    enabled,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminUserInactivity(
  params: AdminUserInactivityQueryParams,
  enabled = true
) {
  const queryClient = useQueryClient();

  return useQuery<AdminUserInactivityResponse, ApiClientError | Error>({
    queryKey: ['adminInactiveUsers', params],
    queryFn: () => executeAdminQuery(queryClient, () => operationsApi.getUserInactivity(params)),
    enabled,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}
