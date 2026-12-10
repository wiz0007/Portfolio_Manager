import { apiClient } from '@/services/api/client';
import { buildQuery } from './queryUtils';
import {
  AdminDashboardAllocation,
  AdminDashboardGrowth,
  AdminDashboardGrowthParams,
  AdminDashboardMarketData,
  AdminDashboardOverview,
  AdminDashboardQueryParams,
} from '../types/adminDashboard';

export const dashboardApi = {
  getOverview(params: AdminDashboardQueryParams = {}): Promise<AdminDashboardOverview> {
    const qs = buildQuery({ ...params });
    return apiClient.get<AdminDashboardOverview>(`/admin/dashboard/overview/${qs}`);
  },

  getAllocation(params: AdminDashboardQueryParams = {}): Promise<AdminDashboardAllocation> {
    const qs = buildQuery({ ...params });
    return apiClient.get<AdminDashboardAllocation>(`/admin/dashboard/asset-allocation/${qs}`);
  },

  getGrowth(params: AdminDashboardGrowthParams = {}): Promise<AdminDashboardGrowth> {
    const qs = buildQuery({ ...params });
    return apiClient.get<AdminDashboardGrowth>(`/admin/dashboard/valuation-growth/${qs}`);
  },

  getMarketDataStatus(): Promise<AdminDashboardMarketData> {
    return apiClient.get<AdminDashboardMarketData>('/admin/dashboard/market-data/');
  },
};
