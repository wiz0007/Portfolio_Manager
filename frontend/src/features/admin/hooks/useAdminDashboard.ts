import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { dashboardApi } from '../api/dashboardApi';
import { executeAdminQuery } from './useAdminSession';
import {
  AdminDashboardAllocation,
  AdminDashboardGrowth,
  AdminDashboardGrowthParams,
  AdminDashboardMarketData,
  AdminDashboardOverview,
  AdminDashboardQueryParams,
} from '../types/adminDashboard';

function keepCompatibleDashboardPlaceholder<T>(
  previousData: T | undefined,
  previousQuery: { state: { status: string }; queryKey: readonly unknown[] } | undefined,
  params: AdminDashboardQueryParams | AdminDashboardGrowthParams
): T | undefined {
  if (!previousQuery || previousQuery.state.status === 'error') {
    return undefined;
  }
  const prevParams = previousQuery.queryKey?.[1] as
    | (AdminDashboardQueryParams & Partial<AdminDashboardGrowthParams>)
    | undefined;
  if (!prevParams) {
    return undefined;
  }
  if (
    prevParams.demo_mode !== params.demo_mode ||
    prevParams.reporting_currency !== params.reporting_currency
  ) {
    return undefined;
  }
  return previousData;
}

export function useAdminDashboardOverview(params: AdminDashboardQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<AdminDashboardOverview, ApiClientError | Error>({
    queryKey: ['adminDashboardOverview', params],
    queryFn: () => executeAdminQuery(queryClient, () => dashboardApi.getOverview(params)),
    placeholderData: (previousData, previousQuery) =>
      keepCompatibleDashboardPlaceholder(previousData, previousQuery, params),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminDashboardAllocation(params: AdminDashboardQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<AdminDashboardAllocation, ApiClientError | Error>({
    queryKey: ['adminDashboardAllocation', params],
    queryFn: () => executeAdminQuery(queryClient, () => dashboardApi.getAllocation(params)),
    placeholderData: (previousData, previousQuery) =>
      keepCompatibleDashboardPlaceholder(previousData, previousQuery, params),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminDashboardGrowth(params: AdminDashboardGrowthParams) {
  const queryClient = useQueryClient();

  return useQuery<AdminDashboardGrowth, ApiClientError | Error>({
    queryKey: ['adminDashboardGrowth', params],
    queryFn: () => executeAdminQuery(queryClient, () => dashboardApi.getGrowth(params)),
    placeholderData: (previousData, previousQuery) =>
      keepCompatibleDashboardPlaceholder(previousData, previousQuery, params),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminDashboardMarketData() {
  const queryClient = useQueryClient();

  return useQuery<AdminDashboardMarketData, ApiClientError | Error>({
    queryKey: ['adminDashboardMarketData'],
    queryFn: () => executeAdminQuery(queryClient, () => dashboardApi.getMarketDataStatus()),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}
