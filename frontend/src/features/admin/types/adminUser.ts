export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface AdminUserListItem {
  id: string;
  full_name: string;
  email: string;
  date_joined: string;
  account_duration: string;
  last_login: string | null;
  last_activity_at: string | null;
  is_active: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  is_demo: boolean;
  email_verified_at: string | null;
  is_email_verified: boolean;
  portfolio_count: number;
  investment_count: number;
  active_investment_count: number;
  closed_investment_count: number;
  current_portfolio_value: string;
  base_currency: string;
  valuation_status: 'COMPLETE' | 'PARTIAL_FX' | 'PARTIAL_VALUATION' | 'NO_HOLDINGS';
  unconverted_holdings_count: number;
  missing_valuation_count: number;
}

export interface AdminUserDetail {
  id: string;
  full_name: string;
  email: string;
  date_joined: string;
  account_duration: string;
  last_login: string | null;
  last_activity_at: string | null;
  is_active: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  is_demo: boolean;
  email_verified_at: string | null;
  is_email_verified: boolean;
  portfolio_summary: {
    total_portfolios: number;
    total_investments: number;
    active_investments: number;
    closed_investments: number;
    aggregate_current_value: string;
    reporting_currency: string;
    valuation_status: 'COMPLETE' | 'PARTIAL_FX' | 'PARTIAL_VALUATION' | 'NO_HOLDINGS';
    unconverted_holdings_count: number;
    missing_fx_currencies: string[];
    missing_valuation_count: number;
  };
  category_distribution: Array<{
    category: string;
    label: string;
    market_value: string;
    percentage: string;
  }>;
}

export interface AdminUserPortfolio {
  id: string;
  name: string;
  description: string;
  base_currency: string;
  created_at: string;
  updated_at: string;
  total_investment_count: number;
  active_investment_count: number;
  closed_investment_count: number;
  current_valuation: string;
  unconverted_holdings_count: number;
}

export interface AdminUserInvestment {
  id: string;
  display_name: string;
  category: string;
  asset_type: string;
  portfolio_id: string;
  portfolio_name: string | null;
  currency: string;
  valuation_method: string;
  initial_value: string | null;
  current_value: string | null;
  is_active: boolean;
  created_at: string;
  acquisition_date: string | null;
  asset_details: Record<string, string | number | boolean | null>;
}

export interface AdminAuditActivityEntry {
  id: string;
  actor_email: string | null;
  actor_type: 'ADMIN' | 'SYSTEM';
  action: string;
  changes: Record<string, unknown>;
  reason: string;
  created_at: string;
}

export interface AdminUserActivityResponse {
  user_id: string;
  date_joined: string;
  last_login: string | null;
  last_activity_at: string | null;
  admin_status_history: AdminAuditActivityEntry[];
}

export interface AdminUsersQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: '' | 'true' | 'false';
  is_verified?: '' | 'true' | 'false';
  is_demo?: '' | 'true' | 'false';
  joined_after?: string;
  joined_before?: string;
  active_after?: string;
  active_before?: string;
  min_portfolios?: string;
  max_portfolios?: string;
  min_investments?: string;
  max_investments?: string;
  ordering?: string;
}

export interface UpdateUserStatusPayload {
  is_active: boolean;
  reason: string;
}

export interface UpdateUserStatusResponse {
  id: string;
  email: string;
  is_active: boolean;
  changed: boolean;
  audit_id?: string;
  sessions_invalidated: number;
  message: string;
}
