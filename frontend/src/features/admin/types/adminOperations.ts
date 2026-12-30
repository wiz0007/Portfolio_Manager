export interface AdminEntityOwner {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  is_demo: boolean;
  is_staff?: boolean;
  is_email_verified?: boolean;
}

export interface AdminEntityPortfolio {
  id: string;
  name: string;
  base_currency?: string;
  is_archived: boolean;
}

export interface AdminEntityInvestment {
  id: string;
  display_name: string;
  category: string;
  asset_type: string;
  is_active: boolean;
  currency?: string;
}

export interface AdminPaginatedResponse<T> {
  count: number;
  next: string | number | null;
  previous: string | number | null;
  page?: number;
  page_size?: number;
  total_pages?: number;
  results: T[];
}

export interface AdminGlobalValuation {
  id: string;
  valuation_date: string | null;
  amount: string;
  currency: string;
  valuation_method: string;
  source: string;
  source_reference: string;
  observed_at: string | null;
  notes: string;
  created_at: string | null;
  created_by_email: string | null;
  investment: AdminEntityInvestment;
  portfolio: AdminEntityPortfolio;
  owner: AdminEntityOwner;
}

export interface AdminValuationsQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  category?: string;
  valuation_method?: string;
  source?: string;
  currency?: string;
  demo_mode?: 'ALL' | 'GENUINE' | 'DEMO';
  date_from?: string;
  date_to?: string;
  ordering?: string;
}

export interface AdminGlobalTransaction {
  id: string;
  transaction_type: string;
  transaction_date: string | null;
  units: string | null;
  price_per_unit: string | null;
  amount: string;
  gross_amount: string | null;
  fees: string;
  taxes: string;
  net_cash_flow: string | null;
  currency: string;
  notes: string;
  reversal_of_id: string | null;
  reversal_reason: string;
  created_at: string | null;
  investment: AdminEntityInvestment;
  portfolio: AdminEntityPortfolio;
  owner: AdminEntityOwner;
}

export interface AdminTransactionsQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  transaction_type?: string;
  category?: string;
  currency?: string;
  is_reversal?: '' | 'true' | 'false';
  demo_mode?: 'ALL' | 'GENUINE' | 'DEMO';
  date_from?: string;
  date_to?: string;
  ordering?: string;
}

export type AdminActivityEventType =
  | 'ALL'
  | 'PORTFOLIO_CREATED'
  | 'USER_REGISTERED'
  | 'USER_VERIFIED'
  | 'USER_LOGIN'
  | 'USER_LAST_ACTIVE'
  | 'USER_INACTIVE_ALERT'
  | 'INVESTMENT_CREATED'
  | 'INVESTMENT_CLOSED'
  | 'ADMIN_AUDIT';

export interface AdminActivityUserInactivity {
  is_inactive_alert: boolean;
  inactivity_period_days: number | null;
  inactivity_period_label: string | null;
  inactivity_threshold_days: number;
  last_seen_at: string | null;
  activity_source: 'ACTIVITY' | 'LOGIN' | 'REGISTERED_ONLY';
}

export interface AdminActivityEvent {
  id: string;
  event_type: Exclude<AdminActivityEventType, 'ALL'>;
  category: 'USER_PRESENCE' | 'INACTIVITY' | 'PORTFOLIO' | 'INVESTMENT' | 'SECURITY';
  severity: 'INFO' | 'SUCCESS' | 'WARNING' | 'SECURITY';
  occurred_at: string;
  title: string;
  description: string;
  user: AdminEntityOwner | null;
  user_inactivity: AdminActivityUserInactivity | null;
  portfolio: AdminEntityPortfolio | null;
  investment: AdminEntityInvestment | null;
  metadata: Record<string, unknown>;
}

export interface AdminActivityLogsSummary {
  total_events: number;
  users_in_scope: number;
  inactive_over_threshold_count: number;
  active_last_7d_count: number;
  portfolios_created_total: number;
  min_inactivity_days: number;
  include_read_logs: boolean;
}

export interface AdminActivityLogsResponse extends AdminPaginatedResponse<AdminActivityEvent> {
  summary: AdminActivityLogsSummary;
}

export interface AdminActivityLogsQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  event_type?: AdminActivityEventType;
  demo_mode?: 'ALL' | 'GENUINE' | 'DEMO';
  user_id?: string;
  portfolio_id?: string;
  min_inactivity_days?: number;
  include_read_logs?: boolean;
  date_from?: string;
  date_to?: string;
}

export interface AdminUserInactivityRow {
  user: AdminEntityOwner;
  date_joined: string | null;
  account_tenure_label: string;
  email_verified_at: string | null;
  last_login: string | null;
  last_activity_at: string | null;
  last_seen_at: string | null;
  activity_source: 'ACTIVITY' | 'LOGIN' | 'REGISTERED_ONLY';
  inactivity_threshold_days: number;
  is_inactive_alert: boolean;
  inactivity_period_days: number | null;
  inactivity_period_label: string | null;
  portfolio_count: number;
  earliest_portfolio_created_at: string | null;
  latest_portfolio_created_at: string | null;
  investment_count: number;
}

export interface AdminUserInactivitySummary {
  total_users_evaluated: number;
  inactive_over_threshold_count: number;
  active_within_threshold_count: number;
  threshold_days: number;
  inactive_only: boolean;
}

export interface AdminUserInactivityResponse extends AdminPaginatedResponse<AdminUserInactivityRow> {
  summary: AdminUserInactivitySummary;
}

export interface AdminUserInactivityQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  demo_mode?: 'ALL' | 'GENUINE' | 'DEMO';
  min_inactivity_days?: number;
  inactive_only?: boolean;
  ordering?: string;
}
