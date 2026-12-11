export type AdminDemoMode = 'GENUINE_ONLY' | 'DEMO_ONLY' | 'COMBINED';

export interface AdminDashboardQueryParams {
  demo_mode?: AdminDemoMode;
  reporting_currency?: string;
}

export interface AdminDashboardGrowthParams extends AdminDashboardQueryParams {
  start_date?: string;
  end_date?: string;
}

export interface AdminTierDistribution {
  no_holdings?: number;
  under_5L: number;
  '5L_to_25L': number;
  '25L_to_1Cr': number;
  '1Cr_plus': number;
  incomplete: number;
}

export interface AdminPortfolioSizeDistribution {
  zero_portfolios: number;
  one_portfolio: number;
  two_to_three_portfolios: number;
  four_plus_portfolios: number;
}

export interface AdminDashboardOverview {
  demo_mode: AdminDemoMode;
  includes_demo_data: boolean;
  as_of_date: string;
  reporting_currency: string;
  total_users: number;
  genuine_users: number;
  demo_users: number;
  portfolio_count: number;
  active_portfolio_count: number;
  archived_portfolio_count: number;
  active_investment_count: number;
  closed_investment_count: number;
  hidden_investment_count: number;
  total_aum: string;
  closed_aum: string;
  closed_last_recorded_valuation?: string;
  valuation_status:
    | 'COMPLETE'
    | 'PARTIAL_FX'
    | 'PARTIAL_VALUATION'
    | 'PARTIAL_DATA'
    | 'STALE_DATA'
    | 'NO_HOLDINGS';
  is_complete?: boolean;
  total_holdings_count?: number;
  verified_holdings_count?: number;
  unconverted_holdings_count: number;
  missing_fx_count?: number;
  missing_fx_currencies: string[];
  stale_fx_holdings_count: number;
  stale_fx_currencies: string[];
  missing_valuation_count: number;
  unverified_valuation_count: number;
  included_holding_count?: number;
  excluded_holding_count?: number;
  tier_distribution: AdminTierDistribution;
  portfolio_size_distribution: AdminPortfolioSizeDistribution;
}

export interface AdminAssetAllocationCategory {
  key: string;
  name: string;
  market_value: string;
  percentage: string;
  holding_count: number;
  user_count: number;
}

export interface AdminDashboardAllocation {
  demo_mode: AdminDemoMode;
  includes_demo_data: boolean;
  as_of_date: string;
  reporting_currency: string;
  denominator_scope: string;
  is_complete: boolean;
  valuation_status: string;
  total_aum: string;
  unconverted_holdings_count: number;
  missing_valuation_count: number;
  stale_fx_holdings_count: number;
  missing_fx_currencies: string[];
  categories: AdminAssetAllocationCategory[];
}

export interface AdminGrowthSeriesPoint {
  date: string;
  total_aum: string;
  valued_holdings_count: number;
  active_users_count: number;
  unconverted_holdings_count: number;
}

export interface AdminDashboardGrowth {
  demo_mode: AdminDemoMode;
  includes_demo_data: boolean;
  reporting_currency: string;
  start_date: string | null;
  end_date: string;
  scope: string;
  valuation_nature: string;
  baseline_snapshot_count: number;
  active_holdings_count?: number;
  missing_snapshot_holdings_count?: number;
  unverified_valuation_count?: number;
  missing_fx_holdings_count?: number;
  is_complete: boolean;
  unconverted_series_points: number;
  series: AdminGrowthSeriesPoint[];
}

export interface AdminSchedulerJobState {
  job_name?: string;
  status?: string;
  last_status?: string;
  failure_category?: string | null;
  has_error?: boolean;
  last_run_at?: string | null;
  last_finished_at?: string | null;
  cooldown_until?: string | null;
  details?: Record<string, unknown>;
}

export interface AdminDashboardMarketData {
  checked_at: string;
  scheduler_jobs: Record<string, AdminSchedulerJobState>;
  coverage_summary: {
    total_active_instruments: number;
    fresh_count: number;
    stale_count: number;
    missing_count: number;
  };
}
