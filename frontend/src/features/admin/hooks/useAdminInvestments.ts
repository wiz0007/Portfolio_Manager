import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiClientError } from '@/services/api/client';
import { portfoliosAssetsApi } from '../api/portfoliosAssetsApi';
import {
  ADMIN_SESSION_QUERY_KEY,
  clearAdminSensitiveQueries,
  executeAdminQuery,
  invalidateAdminDashboardQueries,
  isAuthFailure,
} from './useAdminSession';
import { ADMIN_PORTFOLIOS_QUERY_KEY } from './useAdminPortfolios';
import { ADMIN_USERS_QUERY_KEY } from './useAdminUsers';
import {
  AdminAssetBreakdownQueryParams,
  AdminAssetBreakdownResponse,
  AdminInvestmentDetail,
  AdminInvestmentListItem,
  AdminInvestmentsQueryParams,
  AdminInvestmentTransactionRecord,
  AdminInvestmentValuationRecord,
  AdminMutationResponse,
} from '../types/adminPortfolioAsset';
import { PaginatedResponse } from '../types/adminUser';

export const ADMIN_INVESTMENTS_QUERY_KEY = 'adminInvestments' as const;
export const ADMIN_ASSET_BREAKDOWN_QUERY_KEY = 'adminAssetBreakdown' as const;

export function useAdminAssetBreakdown(params: AdminAssetBreakdownQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<AdminAssetBreakdownResponse, ApiClientError | Error>({
    queryKey: [ADMIN_ASSET_BREAKDOWN_QUERY_KEY, params],
    queryFn: () => executeAdminQuery(queryClient, () => portfoliosAssetsApi.getAssetBreakdown(params)),
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.state.status === 'error' ? undefined : previousData,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminInvestments(params: AdminInvestmentsQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminInvestmentListItem>, ApiClientError | Error>({
    queryKey: [ADMIN_INVESTMENTS_QUERY_KEY, params],
    queryFn: () => executeAdminQuery(queryClient, () => portfoliosAssetsApi.getInvestments(params)),
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.state.status === 'error' ? undefined : previousData,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminInvestmentDetail(investmentId: string) {
  const queryClient = useQueryClient();

  return useQuery<AdminInvestmentDetail, ApiClientError | Error>({
    queryKey: ['adminInvestmentDetail', investmentId],
    queryFn: () => executeAdminQuery(queryClient, () => portfoliosAssetsApi.getInvestmentDetail(investmentId)),
    enabled: Boolean(investmentId),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminInvestmentTransactions(
  investmentId: string,
  page: number,
  pageSize: number,
  enabled: boolean
) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminInvestmentTransactionRecord>, ApiClientError | Error>({
    queryKey: ['adminInvestmentTransactions', investmentId, page, pageSize],
    queryFn: () =>
      executeAdminQuery(queryClient, () =>
        portfoliosAssetsApi.getInvestmentTransactions(investmentId, { page, page_size: pageSize })
      ),
    enabled: Boolean(investmentId) && enabled,
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.queryKey?.[1] === investmentId && previousQuery?.state.status !== 'error'
        ? previousData
        : undefined,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminInvestmentValuations(
  investmentId: string,
  page: number,
  pageSize: number,
  enabled: boolean
) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminInvestmentValuationRecord>, ApiClientError | Error>({
    queryKey: ['adminInvestmentValuations', investmentId, page, pageSize],
    queryFn: () =>
      executeAdminQuery(queryClient, () =>
        portfoliosAssetsApi.getInvestmentValuations(investmentId, { page, page_size: pageSize })
      ),
    enabled: Boolean(investmentId) && enabled,
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.queryKey?.[1] === investmentId && previousQuery?.state.status !== 'error'
        ? previousData
        : undefined,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

function useInvestmentMutation<TPayload>(
  investmentId: string,
  fn: (payload: TPayload) => Promise<AdminMutationResponse>
) {
  const queryClient = useQueryClient();

  return useMutation<AdminMutationResponse, ApiClientError | Error, TPayload>({
    mutationFn: fn,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [ADMIN_INVESTMENTS_QUERY_KEY] });
      queryClient.invalidateQueries({ queryKey: ['adminInvestmentDetail', investmentId] });
      queryClient.invalidateQueries({ queryKey: [ADMIN_PORTFOLIOS_QUERY_KEY] });
      queryClient.invalidateQueries({ queryKey: ['adminPortfolioDetail'] });
      queryClient.invalidateQueries({ queryKey: ['adminPortfolioInvestments'] });
      queryClient.invalidateQueries({ queryKey: [ADMIN_USERS_QUERY_KEY] });
      queryClient.invalidateQueries({ queryKey: ['adminUserDetail'] });
      queryClient.invalidateQueries({ queryKey: ['adminUserInvestments'] });
      queryClient.invalidateQueries({ queryKey: ['adminUserPortfolios'] });
      invalidateAdminDashboardQueries(queryClient);
    },
    onError: (err) => {
      if (isAuthFailure(err)) {
        clearAdminSensitiveQueries(queryClient);
        queryClient.invalidateQueries({ queryKey: ADMIN_SESSION_QUERY_KEY });
      }
    },
  });
}

export function useCloseAdminInvestment(investmentId: string) {
  return useInvestmentMutation<{ closed_date: string; reason: string }>(investmentId, (payload) =>
    portfoliosAssetsApi.closeInvestment(investmentId, payload)
  );
}

export function useReopenAdminInvestment(investmentId: string) {
  return useInvestmentMutation<{ reason: string }>(investmentId, ({ reason }) =>
    portfoliosAssetsApi.reopenInvestment(investmentId, reason)
  );
}

export function useHideAdminInvestment(investmentId: string) {
  return useInvestmentMutation<{ reason: string }>(investmentId, ({ reason }) =>
    portfoliosAssetsApi.hideInvestment(investmentId, reason)
  );
}

export function useRestoreAdminInvestmentVisibility(investmentId: string) {
  return useInvestmentMutation<{ reason: string }>(investmentId, ({ reason }) =>
    portfoliosAssetsApi.restoreInvestmentVisibility(investmentId, reason)
  );
}
