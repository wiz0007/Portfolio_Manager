export interface AppNotification {
  id: string;
  notification_type: 'PRICE_ALERT' | 'TRANSACTION' | 'MARKET_UPDATE' | 'SYSTEM' | 'SYSTEM_UPDATE';
  title: string;
  message: string;
  data?: Record<string, any>;
  metadata?: Record<string, any>;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface UnreadCountResponse {
  unread_count: number;
}
