import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { NotificationBell } from '../components/NotificationBell';
import { apiClient } from '@/services/api/client';

vi.mock('@/services/api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

describe('NotificationBell lazy fetching and pending action states', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    vi.mocked(apiClient.get).mockImplementation(async (url: string) => {
      if (url === '/notifications/unread-count/') {
        return { unread_count: 1 };
      }
      if (url === '/notifications/') {
        return {
          results: [
            {
              id: 'notif-1',
              notification_type: 'PRICE_ALERT',
              title: 'Target Price Reached',
              message: 'RELIANCE crossed target price',
              is_read: false,
              created_at: '2026-12-16T10:00:00Z',
            },
          ],
        };
      }
      return [];
    });
  });

  const renderBell = () =>
    render(
      <QueryClientProvider client={queryClient}>
        <NotificationBell />
      </QueryClientProvider>
    );

  it('fetches unread count on mount without requesting notifications list while closed, then loads when opened', async () => {
    renderBell();

    await waitFor(() => {
      expect(apiClient.get).toHaveBeenCalledWith('/notifications/unread-count/');
    });
    expect(apiClient.get).not.toHaveBeenCalledWith('/notifications/');

    fireEvent.click(screen.getByRole('button', { name: 'Open notifications' }));

    await waitFor(() => {
      expect(apiClient.get).toHaveBeenCalledWith('/notifications/');
      expect(screen.getByText('Target Price Reached')).toBeInTheDocument();
    });
  });

  it('disables mark-as-read button while mark-read request is pending', async () => {
    let resolveMarkRead!: () => void;
    vi.mocked(apiClient.post).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveMarkRead = () => resolve({});
        })
    );

    renderBell();
    fireEvent.click(screen.getByRole('button', { name: 'Open notifications' }));

    const markBtn = await screen.findByRole('button', { name: 'Mark notification as read' });
    expect(markBtn).toBeEnabled();

    fireEvent.click(markBtn);

    await waitFor(() => {
      expect(markBtn).toBeDisabled();
    });

    resolveMarkRead();
    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith('/notifications/notif-1/read/', {});
    });
  });
});
