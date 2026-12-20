import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { AppNotification, UnreadCountResponse } from '../types';

export const notificationKeys = {
  all: ['notifications'] as const,
  list: () => [...notificationKeys.all, 'list'] as const,
  unreadCount: () => [...notificationKeys.all, 'unreadCount'] as const,
};

export const useNotifications = (enabled = true) => {
  return useQuery<AppNotification[]>({
    queryKey: notificationKeys.list(),
    queryFn: async () => {
      const response = await apiClient.get<AppNotification[] | { results?: AppNotification[] }>('/notifications/');
      if (Array.isArray(response)) {
        return response;
      }
      return response.results || [];
    },
    enabled,
    refetchInterval: enabled ? 30000 : false,
  });
};

export const useUnreadNotificationCount = () => {
  return useQuery<number>({
    queryKey: notificationKeys.unreadCount(),
    queryFn: async () => {
      const response = await apiClient.get<UnreadCountResponse>('/notifications/unread-count/');
      return response.unread_count ?? 0;
    },
    refetchInterval: 30000,
  });
};

export const useMarkNotificationRead = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      return apiClient.post(`/notifications/${id}/read/`, {});
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
};

export const useMarkAllNotificationsRead = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      return apiClient.post('/notifications/mark-all-read/', {});
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
};
