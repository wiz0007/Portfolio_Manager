import { apiClient } from '@/services/api/client';
import { PaginatedResponse } from '../types/adminUser';
import { buildQuery } from './queryUtils';
import {
  AdminAssetBreakdownQueryParams,
  AdminAssetBreakdownResponse,
  AdminInvestmentDetail,
  AdminInvestmentListItem,
  AdminInvestmentsQueryParams,
  AdminInvestmentTransactionRecord,
  AdminInvestmentValuationRecord,
  AdminMutationResponse,
  AdminPortfolioDetail,
  AdminPortfolioListItem,
  AdminPortfoliosQueryParams,
} from '../types/adminPortfolioAsset';

export const portfoliosAssetsApi = {
  getPortfolios(params: AdminPortfoliosQueryParams = {}): Promise<PaginatedResponse<AdminPortfolioListItem>> {
    const qs = buildQuery({ ...params });
    return apiClient.get<PaginatedResponse<AdminPortfolioListItem>>(`/admin/portfolios/${qs}`);
  },

  getPortfolioDetail(portfolioId: string): Promise<AdminPortfolioDetail> {
    return apiClient.get<AdminPortfolioDetail>(`/admin/portfolios/${portfolioId}/`);
  },

  getPortfolioInvestments(
    portfolioId: string,
    params: AdminInvestmentsQueryParams = {}
  ): Promise<PaginatedResponse<AdminInvestmentListItem>> {
    const qs = buildQuery({ ...params });
    return apiClient.get<PaginatedResponse<AdminInvestmentListItem>>(
      `/admin/portfolios/${portfolioId}/investments/${qs}`
    );
  },

  archivePortfolio(portfolioId: string, reason: string): Promise<AdminMutationResponse> {
    return apiClient.post<AdminMutationResponse>(`/admin/portfolios/${portfolioId}/archive/`, { reason });
  },

  restorePortfolio(portfolioId: string, reason: string): Promise<AdminMutationResponse> {
    return apiClient.post<AdminMutationResponse>(`/admin/portfolios/${portfolioId}/restore/`, { reason });
  },

  getInvestments(params: AdminInvestmentsQueryParams = {}): Promise<PaginatedResponse<AdminInvestmentListItem>> {
    const qs = buildQuery({ ...params });
    return apiClient.get<PaginatedResponse<AdminInvestmentListItem>>(`/admin/investments/${qs}`);
  },

  getAssetBreakdown(params: AdminAssetBreakdownQueryParams = {}): Promise<AdminAssetBreakdownResponse> {
    const qs = buildQuery({ ...params });
    return apiClient.get<AdminAssetBreakdownResponse>(`/admin/assets/summary/${qs}`);
  },

  getInvestmentDetail(investmentId: string): Promise<AdminInvestmentDetail> {
    return apiClient.get<AdminInvestmentDetail>(`/admin/investments/${investmentId}/`);
  },

  getInvestmentTransactions(
    investmentId: string,
    params: { page?: number; page_size?: number } = {}
  ): Promise<PaginatedResponse<AdminInvestmentTransactionRecord>> {
    const qs = buildQuery(params);
    return apiClient.get<PaginatedResponse<AdminInvestmentTransactionRecord>>(
      `/admin/investments/${investmentId}/transactions/${qs}`
    );
  },

  getInvestmentValuations(
    investmentId: string,
    params: { page?: number; page_size?: number } = {}
  ): Promise<PaginatedResponse<AdminInvestmentValuationRecord>> {
    const qs = buildQuery(params);
    return apiClient.get<PaginatedResponse<AdminInvestmentValuationRecord>>(
      `/admin/investments/${investmentId}/valuations/${qs}`
    );
  },

  closeInvestment(
    investmentId: string,
    payload: { closed_date: string; reason: string }
  ): Promise<AdminMutationResponse> {
    return apiClient.post<AdminMutationResponse>(`/admin/investments/${investmentId}/close/`, payload);
  },

  reopenInvestment(investmentId: string, reason: string): Promise<AdminMutationResponse> {
    return apiClient.post<AdminMutationResponse>(`/admin/investments/${investmentId}/reopen/`, { reason });
  },

  hideInvestment(investmentId: string, reason: string): Promise<AdminMutationResponse> {
    return apiClient.post<AdminMutationResponse>(`/admin/investments/${investmentId}/hide/`, { reason });
  },

  restoreInvestmentVisibility(investmentId: string, reason: string): Promise<AdminMutationResponse> {
    return apiClient.post<AdminMutationResponse>(`/admin/investments/${investmentId}/restore-visibility/`, { reason });
  },
};
