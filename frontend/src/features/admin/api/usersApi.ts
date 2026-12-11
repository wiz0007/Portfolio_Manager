import { apiClient } from '@/services/api/client';
import { buildQuery } from './queryUtils';
import {
  AdminUserActivityResponse,
  AdminUserDetail,
  AdminUserInvestment,
  AdminUserListItem,
  AdminUserPortfolio,
  AdminUsersQueryParams,
  PaginatedResponse,
  UpdateUserStatusPayload,
  UpdateUserStatusResponse,
} from '../types/adminUser';

export const usersApi = {
  getUsers(params: AdminUsersQueryParams = {}): Promise<PaginatedResponse<AdminUserListItem>> {
    const qs = buildQuery({
      page: params.page,
      page_size: params.page_size,
      search: params.search,
      is_active: params.is_active,
      is_verified: params.is_verified,
      is_demo: params.is_demo,
      joined_after: params.joined_after,
      joined_before: params.joined_before,
      active_after: params.active_after,
      active_before: params.active_before,
      min_portfolios: params.min_portfolios,
      max_portfolios: params.max_portfolios,
      min_investments: params.min_investments,
      max_investments: params.max_investments,
      ordering: params.ordering,
    });
    return apiClient.get<PaginatedResponse<AdminUserListItem>>(`/admin/users/${qs}`);
  },

  getUserDetail(userId: string): Promise<AdminUserDetail> {
    return apiClient.get<AdminUserDetail>(`/admin/users/${userId}/`);
  },

  getUserPortfolios(
    userId: string,
    params: { page?: number; search?: string; ordering?: string } = {}
  ): Promise<PaginatedResponse<AdminUserPortfolio>> {
    const qs = buildQuery(params);
    return apiClient.get<PaginatedResponse<AdminUserPortfolio>>(`/admin/users/${userId}/portfolios/${qs}`);
  },

  getUserInvestments(
    userId: string,
    params: { page?: number; category?: string; search?: string } = {}
  ): Promise<PaginatedResponse<AdminUserInvestment>> {
    const qs = buildQuery(params);
    return apiClient.get<PaginatedResponse<AdminUserInvestment>>(`/admin/users/${userId}/investments/${qs}`);
  },

  getUserActivity(userId: string): Promise<AdminUserActivityResponse> {
    return apiClient.get<AdminUserActivityResponse>(`/admin/users/${userId}/activity/`);
  },

  updateUserStatus(userId: string, payload: UpdateUserStatusPayload): Promise<UpdateUserStatusResponse> {
    return apiClient.patch<UpdateUserStatusResponse>(`/admin/users/${userId}/status/`, payload);
  },
};
