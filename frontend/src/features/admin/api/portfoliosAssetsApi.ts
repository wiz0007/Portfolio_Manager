import { apiClient } from '@/services/api/client';
import { PaginatedResponse } from '../types/adminUser';
import {
  AdminInvestmentDetail,
  AdminInvestmentListItem,
  AdminInvestmentsQueryParams,
  AdminMutationResponse,
  AdminPortfolioDetail,
  AdminPortfolioListItem,
  AdminPortfoliosQueryParams,
} from '../types/adminPortfolioAsset';

function buildQuery(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      sp.set(k, String(v));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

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

  getInvestmentDetail(investmentId: string): Promise<AdminInvestmentDetail> {
    return apiClient.get<AdminInvestmentDetail>(`/admin/investments/${investmentId}/`);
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
