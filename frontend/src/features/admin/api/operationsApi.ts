import { apiClient } from '@/services/api/client';
import { buildQuery } from './queryUtils';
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

export const operationsApi = {
  getValuations(
    params: AdminValuationsQueryParams = {}
  ): Promise<AdminPaginatedResponse<AdminGlobalValuation>> {
    const qs = buildQuery({ ...params });
    return apiClient.get<AdminPaginatedResponse<AdminGlobalValuation>>(`/admin/valuations/${qs}`);
  },

  getTransactions(
    params: AdminTransactionsQueryParams = {}
  ): Promise<AdminPaginatedResponse<AdminGlobalTransaction>> {
    const qs = buildQuery({ ...params });
    return apiClient.get<AdminPaginatedResponse<AdminGlobalTransaction>>(`/admin/transactions/${qs}`);
  },

  getActivityLogs(params: AdminActivityLogsQueryParams = {}): Promise<AdminActivityLogsResponse> {
    const { include_read_logs, ...rest } = params;
    const qs = buildQuery({
      ...rest,
      include_read_logs: include_read_logs === undefined ? undefined : String(include_read_logs),
    });
    return apiClient.get<AdminActivityLogsResponse>(`/admin/activity-logs/${qs}`);
  },

  getUserInactivity(
    params: AdminUserInactivityQueryParams = {}
  ): Promise<AdminUserInactivityResponse> {
    const { inactive_only, ...rest } = params;
    const qs = buildQuery({
      ...rest,
      inactive_only: inactive_only === undefined ? undefined : String(inactive_only),
    });
    return apiClient.get<AdminUserInactivityResponse>(`/admin/activity-logs/inactivity/${qs}`);
  },
};
