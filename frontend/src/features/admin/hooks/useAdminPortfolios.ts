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
import { ADMIN_USERS_QUERY_KEY } from './useAdminUsers';
import {
  AdminInvestmentListItem,
  AdminInvestmentsQueryParams,
  AdminMutationResponse,
  AdminPortfolioDetail,
  AdminPortfolioListItem,
  AdminPortfoliosQueryParams,
} from '../types/adminPortfolioAsset';
import { PaginatedResponse } from '../types/adminUser';

export const ADMIN_PORTFOLIOS_QUERY_KEY = 'adminPortfolios' as const;

export function useAdminPortfolios(params: AdminPortfoliosQueryParams) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminPortfolioListItem>, ApiClientError | Error>({
    queryKey: [ADMIN_PORTFOLIOS_QUERY_KEY, params],
    queryFn: () => executeAdminQuery(queryClient, () => portfoliosAssetsApi.getPortfolios(params)),
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.state.status === 'error' ? undefined : previousData,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminPortfolioDetail(portfolioId: string) {
  const queryClient = useQueryClient();

  return useQuery<AdminPortfolioDetail, ApiClientError | Error>({
    queryKey: ['adminPortfolioDetail', portfolioId],
    queryFn: () => executeAdminQuery(queryClient, () => portfoliosAssetsApi.getPortfolioDetail(portfolioId)),
    enabled: Boolean(portfolioId),
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

export function useAdminPortfolioInvestments(
  portfolioId: string,
  params: AdminInvestmentsQueryParams = {},
  enabled = true
) {
  const queryClient = useQueryClient();

  return useQuery<PaginatedResponse<AdminInvestmentListItem>, ApiClientError | Error>({
    queryKey: ['adminPortfolioInvestments', portfolioId, params],
    queryFn: () =>
      executeAdminQuery(queryClient, () => portfoliosAssetsApi.getPortfolioInvestments(portfolioId, params)),
    enabled: Boolean(portfolioId) && enabled,
    placeholderData: (previousData, previousQuery) =>
      previousQuery?.queryKey?.[1] === portfolioId && previousQuery?.state.status !== 'error'
        ? previousData
        : undefined,
    staleTime: 15 * 1000,
    gcTime: 60 * 1000,
    retry: false,
  });
}

function usePortfolioLifecycleMutation(
  portfolioId: string,
  fn: (reason: string) => Promise<AdminMutationResponse>
) {
  const queryClient = useQueryClient();

  return useMutation<AdminMutationResponse, ApiClientError | Error, { reason: string }>({
    mutationFn: ({ reason }) => fn(reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [ADMIN_PORTFOLIOS_QUERY_KEY] });
      queryClient.invalidateQueries({ queryKey: ['adminPortfolioDetail', portfolioId] });
      queryClient.invalidateQueries({ queryKey: ['adminPortfolioInvestments', portfolioId] });
      queryClient.invalidateQueries({ queryKey: ['adminInvestments'] });
      queryClient.invalidateQueries({ queryKey: [ADMIN_USERS_QUERY_KEY] });
      queryClient.invalidateQueries({ queryKey: ['adminUserDetail'] });
      queryClient.invalidateQueries({ queryKey: ['adminUserPortfolios'] });
      queryClient.invalidateQueries({ queryKey: ['adminUserInvestments'] });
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

export function useArchiveAdminPortfolio(portfolioId: string) {
  return usePortfolioLifecycleMutation(portfolioId, (reason) =>
    portfoliosAssetsApi.archivePortfolio(portfolioId, reason)
  );
}

export function useRestoreAdminPortfolio(portfolioId: string) {
  return usePortfolioLifecycleMutation(portfolioId, (reason) =>
    portfoliosAssetsApi.restorePortfolio(portfolioId, reason)
  );
}
