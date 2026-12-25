export interface AdminPortfolioCustomerSummary {
  id: string | null;
  full_name: string;
  email: string;
  is_active: boolean;
  is_demo?: boolean;
}

export interface AdminPortfolioListItem {
  id: string;
  name: string;
  base_currency: string;
  is_archived: boolean;
  customer: AdminPortfolioCustomerSummary;
  total_investment_count: number;
  active_investment_count: number;
  closed_investment_count: number;
  hidden_investment_count: number;
  current_valuation: string;
  active_current_valuation?: string;
  closed_last_recorded_valuation?: string;
  combined_recorded_valuation?: string;
  valuation_status?:
    | 'NO_HOLDINGS'
    | 'COMPLETE'
    | 'PARTIAL_FX'
    | 'PARTIAL_VALUATION'
    | 'PARTIAL_DATA'
    | 'STALE_DATA';
  is_complete?: boolean;
  unconverted_holdings_count: number;
  reporting_currency?: string;
  reporting_valuation?: string | null;
  reporting_unconverted_holdings_count?: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface AdminPortfoliosQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: '' | 'active' | 'archived';
  currency?: string;
  customer_id?: string;
  ordering?: string;
}

export interface AdminUnconvertedCurrencyTotal {
  currency: string;
  active_amount: string;
  closed_amount: string;
  total_amount: string;
  holdings_count: number;
}

export interface AdminPortfolioAllocationItem {
  category: string;
  label: string;
  market_value: string;
  percentage: string;
}

export interface AdminPortfolioDetail {
  id: string;
  name: string;
  description: string;
  base_currency: string;
  is_archived: boolean;
  created_at: string | null;
  updated_at: string | null;
  owner: AdminPortfolioCustomerSummary;
  financial_summary: {
    total_current_valuation: string;
    active_valuation: string;
    active_current_valuation?: string;
    closed_valuation: string;
    closed_last_recorded_valuation?: string;
    combined_recorded_valuation?: string;
    valuation_currency: string;
    as_of_date?: string;
    valuation_status:
      | 'NO_HOLDINGS'
      | 'COMPLETE'
      | 'PARTIAL_FX'
      | 'PARTIAL_VALUATION'
      | 'PARTIAL_DATA'
      | 'STALE_DATA';
    is_complete?: boolean;
    total_investments: number;
    active_investments: number;
    closed_investments: number;
    visible_investments: number;
    hidden_investments: number;
    verified_holdings_count?: number;
    unverified_valuation_count?: number;
    unconverted_holdings_count: number;
    missing_fx_currencies: string[];
    missing_valuation_count: number;
    included_holding_count?: number;
    excluded_holding_count?: number;
    unconverted_currency_totals: AdminUnconvertedCurrencyTotal[];
  };
  category_allocation: AdminPortfolioAllocationItem[];
}

export interface AdminInvestmentListItem {
  id: string;
  display_name: string;
  category: string;
  asset_type: string;
  currency: string;
  valuation_method: string;
  initial_value: string | null;
  current_value: string | null;
  is_active: boolean;
  is_visible: boolean;
  acquisition_date: string | null;
  closed_date: string | null;
  closure_reason: string | null;
  created_at: string | null;
  updated_at: string | null;
  customer: {
    id: string | null;
    full_name: string;
    email: string;
  };
  portfolio: {
    id: string | null;
    name: string;
    base_currency: string;
    is_archived: boolean;
  };
}

export interface AdminInvestmentsQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  category?: string;
  is_active?: '' | 'true' | 'false';
  is_visible?: '' | 'true' | 'false';
  valuation_method?: string;
  currency?: string;
  portfolio_id?: string;
  customer_id?: string;
  ordering?: string;
}

export interface AdminInvestmentValuationRecord {
  id: string;
  valuation_date: string | null;
  amount: string;
  currency: string;
  valuation_method: string;
  source: string;
  source_reference?: string | null;
  observed_at?: string | null;
  notes?: string;
  created_at: string | null;
}

export interface AdminInvestmentTransactionRecord {
  id: string;
  transaction_type: string;
  transaction_date: string | null;
  units: string | null;
  price_per_unit: string | null;
  amount: string;
  gross_amount: string | null;
  fees: string;
  taxes: string;
  net_cash_flow?: string | null;
  currency: string;
  notes: string;
  reversal_of_id: string | null;
  reversal_reason?: string | null;
  created_at: string | null;
}

export interface AdminInvestmentDetail {
  id: string;
  display_name: string;
  category: string;
  asset_type: string;
  currency: string;
  notes: string;
  valuation_method: string;
  initial_value: string | null;
  current_value: string | null;
  is_active: boolean;
  is_visible: boolean;
  acquisition_date: string | null;
  closed_date: string | null;
  closure_reason: string | null;
  lifecycle_consistent: boolean;
  created_at: string | null;
  updated_at: string | null;
  instrument_summary: string | null;
  owner: AdminPortfolioCustomerSummary;
  portfolio: {
    id: string;
    name: string;
    base_currency: string;
    is_archived: boolean;
  };
  latest_valuation: AdminInvestmentValuationRecord | null;
  asset_details: Record<string, unknown>;
  valuation_count: number;
  transaction_count: number;
  preview_limit?: number;
  has_more_valuations?: boolean;
  has_more_transactions?: boolean;
  valuations: AdminInvestmentValuationRecord[];
  transactions: AdminInvestmentTransactionRecord[];
}

export interface AdminMutationResponse {
  id: string;
  audit_id?: string;
  message: string;
  is_archived?: boolean;
  is_active?: boolean;
  is_visible?: boolean;
  closed_date?: string | null;
  closure_reason?: string | null;
}

export interface AdminAssetHolderItem {
  investment_id: string;
  display_name: string;
  user: {
    id: string;
    full_name: string;
    email: string;
    is_active: boolean;
    is_demo: boolean;
  };
  portfolio: {
    id: string | null;
    name: string;
    is_archived: boolean;
  };
  quantity: string | null;
  unit_label: string;
  currency: string;
  initial_value: string | null;
  current_value: string | null;
  reporting_current_value: string | null;
  share_percentage: string;
  is_active: boolean;
  is_visible: boolean;
  acquisition_date: string | null;
}

export interface AdminAssetBreakdownItem {
  asset_key: string;
  category: string;
  category_label: string;
  asset_label: string;
  sublabel: string;
  holder_count: number;
  holding_count: number;
  total_quantity: string | null;
  unit_label: string;
  reporting_currency: string;
  total_initial_value: string;
  total_current_value: string;
  unconverted_holdings_count: number;
  holders: AdminAssetHolderItem[];
}

export interface AdminAssetBreakdownResponse {
  count: number;
  page: number;
  page_size: number;
  next: number | null;
  previous: number | null;
  reporting_currency: string;
  demo_mode: 'GENUINE_ONLY' | 'DEMO_ONLY' | 'COMBINED';
  summary: {
    unique_assets: number;
    total_holdings: number;
    distinct_holders: number;
    total_current_value: string;
    total_initial_value: string;
    unconverted_holdings_count: number;
  };
  results: AdminAssetBreakdownItem[];
}

export interface AdminAssetBreakdownQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  category?: string;
  is_active?: '' | 'true' | 'false';
  demo_mode?: 'COMBINED' | 'GENUINE_ONLY' | 'DEMO_ONLY';
  reporting_currency?: string;
  ordering?: string;
}
