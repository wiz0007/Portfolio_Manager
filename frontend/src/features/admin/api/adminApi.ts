import { apiClient } from '@/services/api/client';
import { AdminSession } from '../types/admin';

export const adminApi = {
  async getSession(): Promise<AdminSession> {
    return apiClient.get<AdminSession>('/admin/me/');
  },
};
