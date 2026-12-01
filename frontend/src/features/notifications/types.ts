export interface AppNotification {
  id: string;
  notification_type: 'PRICE_ALERT' | 'SYSTEM' | 'SYSTEM_UPDATE';
  title: string;
  message: string;
  metadata?: Record<string, any>;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface UnreadCountResponse {
  unread_count: number;
}
