export type AssetClassType =
  | 'EQUITY'
  | 'MUTUAL_FUND'
  | 'COMMODITY'
  | 'FIXED_INCOME'
  | 'REAL_ESTATE'
  | 'CRYPTO'
  | 'INDEX'
  | 'CASH_EQUIVALENT';

export type MarketCapFilter = 'ALL' | 'LARGE_CAP' | 'MID_CAP' | 'SMALL_CAP' | 'MICRO_CAP';
export type MarketDirectorySort = 'market_cap_desc' | 'market_cap_asc' | 'symbol_asc';

export interface MutualFundHoldingItem {
  name: string;
  asset_type: string;
  instrument_type: string;
  sector?: string | null;
  rating?: string | null;
  percentage: number;
  market_value_cr?: number | null;
}

export interface MutualFundAllocationItem {
  name: string;
  percentage: number;
}

export interface MutualFundComposition {
  as_of_date?: string | null;
  source?: string | null;
  fund_house?: string | null;
  category?: string | null;
  sub_category?: string | null;
  benchmark?: string | null;
  aum_cr?: number | null;
  expense_ratio_pct?: number | null;
  fund_manager?: string | null;
  risk_level?: string | null;
  portfolio_turnover?: number | null;
  total_holdings?: number;
  asset_allocation: MutualFundAllocationItem[];
  sector_allocation: MutualFundAllocationItem[];
  holdings: MutualFundHoldingItem[];
}

export interface InstrumentReferenceData {
  sector: string;
  industry: string;
  market_cap_category: string;
  market_cap?: string | null;
  lot_size: number;
  tick_size: string;
  website: string;
  details?: { composition?: MutualFundComposition } & Record<string, unknown>;
}

export interface MarketQuote {
  id?: string;
  instrument_id?: string;
  symbol: string;
  price: string | null;
  open_price?: string | null;
  high_price?: string | null;
  low_price?: string | null;
  close_price?: string | null;
  volume?: number | null;
  change_amount?: string | null;
  change_percent?: string | null;
  provider: string;
  is_synthetic: boolean;
  interval?: string;
  currency: string;
  timestamp: string;
}

export interface Instrument {
  id: string;
  symbol: string;
  name: string;
  asset_class: AssetClassType;
  product_type?: string;
  exchange: string;
  currency: string;
  isin?: string | null;
  scheme_code?: string | null;
  status?: string;
  is_active: boolean;
  reference_data?: InstrumentReferenceData | null;
  composition?: MutualFundComposition | null;
  latest_quote?: MarketQuote | null;
  created_at: string;
  updated_at: string;
}

export interface HistoricalPoint {
  timestamp: string;
  price: string;
  open_price?: string | null;
  high_price?: string | null;
  low_price?: string | null;
  close_price?: string | null;
  volume?: number | null;
  change_amount?: string | null;
  change_percent?: string | null;
  interval: string;
  is_synthetic: boolean;
  source?: string;
  trust_class?: string;
  price_type?: string;
  currency?: string;
  unit?: string;
}

export interface HistoricalSeriesResponse {
  instrument_id: string;
  series_id: string | null;
  data_version: number | null;
  frequency: string;
  price_type: string | null;
  currency: string;
  unit: string;
  start_date: string | null;
  end_date: string | null;
  last_published_at: string | null;
  trust_class: string;
  message: string;
  points: HistoricalPoint[];
}

export interface MarketOverviewItem {
  id: string;
  symbol: string;
  name: string;
  asset_class: string;
  exchange: string;
  price: string | null;
  high_price?: string | null;
  low_price?: string | null;
  volume?: number | null;
  monthly_volume?: number | null;
  change_amount: string | null;
  change_percent: string | null;
  change_30d_percent?: string | null;
  is_synthetic: boolean;
  timestamp: string;
  market_cap?: string | null;
  volume_24h?: string | null;
  fund_house?: string | null;
  scheme_code?: string | null;
  isin?: string | null;
  plan_type?: string | null;
  option_type?: string | null;
  sector?: string | null;
  market_cap_category?: string | null;
}

export interface TopMoverItem {
  id: string;
  symbol: string;
  name: string;
  asset_class: string;
  exchange: string;
  price: string;
  change_amount: string;
  change_percent: string;
  currency: string;
  timestamp: string;
}

export type MoverHorizon = '1D' | '1W' | '1M';

export interface MarketMoversMap {
  '1D': TopMoverItem[];
  '1W': TopMoverItem[];
  '1M': TopMoverItem[];
}

export interface MarketCategoryCounts {
  EQUITY: number;
  MUTUAL_FUND: number;
  CRYPTO: number;
  INDEX: number;
}

export interface MarketDirectoryResponse {
  asset_class: 'EQUITY' | 'MUTUAL_FUND' | 'CRYPTO' | 'INDEX';
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
  sort?: MarketDirectorySort;
  market_cap_category?: string | null;
  counts: MarketCategoryCounts;
  results: MarketOverviewItem[];
}

export interface MarketOverviewData {
  indices: MarketOverviewItem[];
  equities: MarketOverviewItem[];
  mutual_funds: MarketOverviewItem[];
  cryptocurrencies?: MarketOverviewItem[];
  movers?: MarketMoversMap;
  counts?: MarketCategoryCounts;
  is_demo_mode: boolean;
  demo_notice: string;
}

export interface ProviderHealthReport {
  name: string;
  is_available: boolean;
  latency_ms?: number | null;
  last_checked: string;
  message: string;
  mode: string;
  metadata?: Record<string, unknown>;
}

export type InstrumentRequestStatus =
  | 'PENDING'
  | 'MATCHED'
  | 'APPROVED'
  | 'MORE_INFO_REQUESTED'
  | 'REJECTED'
  | 'DUPLICATE';

export interface InstrumentRequest {
  id: string;
  user_email: string;
  raw_name: string;
  asset_class: AssetClassType;
  product_type?: string;
  symbol: string;
  exchange: string;
  isin?: string | null;
  scheme_code?: string | null;
  notes: string;
  status: InstrumentRequestStatus;
  matched_instrument?: string | null;
  matched_instrument_symbol?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  rejection_reason?: string;
  created_at: string;
  updated_at: string;
}

export interface InstrumentCoverage {
  id: string;
  instrument: string;
  symbol: string;
  canonical_name: string;
  asset_class: string;
  price_type: string;
  currency: string;
  unit: string;
  cadence: string;
  market_timezone: string;
  freshness_hours: number;
  grace_period_hours: number;
  preferred_source: string;
  status: string;
  last_attempt_at?: string | null;
  last_published_at?: string | null;
  notes?: string;
}

export type ObservationStatus = 'DRAFT' | 'PENDING_REVIEW' | 'PUBLISHED' | 'REJECTED';

export interface PriceObservation {
  id: string;
  instrument: string;
  symbol: string;
  instrument_name: string;
  price_type: string;
  value: string;
  currency: string;
  unit: string;
  effective_at: string;
  source: string;
  source_reference?: string;
  notes?: string;
  status: ObservationStatus;
  is_synthetic: boolean;
  recorded_by: string;
  recorded_by_email?: string;
  published_by?: string | null;
  published_by_email?: string | null;
  published_at?: string | null;
  rejection_reason?: string;
  correction_of?: string | null;
  correction_reason?: string;
  created_at: string;
}

export interface MarketDataWorklistItem {
  id: string;
  worklist: string;
  instrument: string;
  coverage?: string | null;
  canonical_name: string;
  symbol: string;
  exchange: string;
  isin?: string | null;
  asset_class: string;
  product_type: string;
  expected_price_type: string;
  currency: string;
  unit: string;
  effective_date: string;
  due_reason: string;
  status: string;
  last_published_price?: string | null;
  last_published_date?: string | null;
  source_guidance: string;
  notes: string;
}

export interface MarketDataWorklist {
  id: string;
  worklist_date: string;
  status: string;
  total_items: number;
  completed_items: number;
  metadata?: Record<string, unknown>;
  items: MarketDataWorklistItem[];
  generated_at: string;
}

export interface ImportRowError {
  row_number: number;
  field: string;
  error: string;
  raw_data?: Record<string, unknown>;
}

export interface ImportPreviewResult {
  filename: string;
  total_rows: number;
  valid_count: number;
  error_count: number;
  valid_rows: Array<{
    row_number: number;
    instrument_id: string;
    symbol: string;
    instrument_name: string;
    price_type: string;
    value: string;
    currency: string;
    unit: string;
    effective_at: string;
    source: string;
    source_reference?: string;
    notes?: string;
  }>;
  errors: ImportRowError[];
}
