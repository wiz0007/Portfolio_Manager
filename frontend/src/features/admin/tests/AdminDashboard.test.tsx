import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/app/providers';
import { ApiClientError } from '@/services/api/client';
import { adminApi } from '@/features/admin/api/adminApi';
import { dashboardApi } from '@/features/admin/api/dashboardApi';
import { AdminProtectedRoute } from '@/features/admin/routes/AdminProtectedRoute';
import { AdminLayout } from '@/features/admin/layouts/AdminLayout';
import { AdminDashboardPage } from '@/features/admin/pages/AdminDashboardPage';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/admin/api/adminApi', () => ({
  adminApi: {
    getSession: vi.fn(),
  },
}));

vi.mock('@/features/admin/api/dashboardApi', () => ({
  dashboardApi: {
    getOverview: vi.fn(),
    getAllocation: vi.fn(),
    getGrowth: vi.fn(),
    getMarketDataStatus: vi.fn(),
  },
}));

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useLogout: vi.fn(),
}));

const BASE_OVERVIEW = {
  demo_mode: 'GENUINE_ONLY' as const,
  includes_demo_data: false,
  as_of_date: '2026-12-10',
  reporting_currency: 'INR',
  total_users: 5,
  genuine_users: 5,
  demo_users: 0,
  portfolio_count: 8,
  active_portfolio_count: 7,
  archived_portfolio_count: 1,
  active_investment_count: 14,
  closed_investment_count: 2,
  hidden_investment_count: 1,
  total_aum: '2850000.00',
  closed_aum: '150000.00',
  valuation_status: 'COMPLETE' as const,
  unconverted_holdings_count: 0,
  missing_fx_currencies: [],
  stale_fx_holdings_count: 0,
  stale_fx_currencies: [],
  missing_valuation_count: 0,
  unverified_valuation_count: 0,
  tier_distribution: {
    under_5L: 2,
    '5L_to_25L': 2,
    '25L_to_1Cr': 1,
    '1Cr_plus': 0,
    incomplete: 0,
  },
  portfolio_size_distribution: {
    zero_portfolios: 0,
    one_portfolio: 2,
    two_to_three_portfolios: 3,
    four_plus_portfolios: 0,
  },
};

const BASE_ALLOCATION = {
  demo_mode: 'GENUINE_ONLY' as const,
  includes_demo_data: false,
  as_of_date: '2026-12-10',
  reporting_currency: 'INR',
  denominator_scope: 'CONVERTED_ACTIVE_HOLDINGS',
  is_complete: true,
  valuation_status: 'COMPLETE',
  total_aum: '2850000.00',
  unconverted_holdings_count: 0,
  missing_valuation_count: 0,
  stale_fx_holdings_count: 0,
  missing_fx_currencies: [],
  categories: [
    {
      key: 'EQUITY',
      name: 'Listed Equities',
      market_value: '1850000.00',
      percentage: '64.91',
      holding_count: 8,
      user_count: 4,
    },
    {
      key: 'GOLD',
      name: 'Gold & Precious Metals',
      market_value: '1000000.00',
      percentage: '35.09',
      holding_count: 6,
      user_count: 3,
    },
  ],
};

const BASE_GROWTH = {
  demo_mode: 'GENUINE_ONLY' as const,
  includes_demo_data: false,
  reporting_currency: 'INR',
  start_date: null,
  end_date: '2026-12-10',
  scope: 'ACTIVE_INVESTMENTS_CURRENT_OWNERS',
  valuation_nature: 'RECORDED_VALUATION_SNAPSHOTS',
  baseline_snapshot_count: 2,
  is_complete: true,
  unconverted_series_points: 0,
  series: [
    {
      date: '2026-11-01',
      total_aum: '2400000.00',
      valued_holdings_count: 10,
      active_users_count: 4,
      unconverted_holdings_count: 0,
    },
    {
      date: '2026-12-01',
      total_aum: '2850000.00',
      valued_holdings_count: 14,
      active_users_count: 5,
      unconverted_holdings_count: 0,
    },
  ],
};

const BASE_MARKET_DATA = {
  checked_at: '2026-12-10T05:00:00+00:00',
  scheduler_jobs: {
    equity_daily_sync: { last_status: 'SUCCEEDED' },
    crypto_hourly_sync: { last_status: 'SUCCEEDED' },
  },
  coverage_summary: {
    total_active_instruments: 25,
    fresh_count: 23,
    stale_count: 1,
    missing_count: 1,
  },
};

function renderDashboardApp() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <MemoryRouter initialEntries={['/admin-panel/dashboard']}>
            <Routes>
              <Route path="/admin-panel" element={<AdminProtectedRoute />}>
                <Route element={<AdminLayout />}>
                  <Route path="dashboard" element={<AdminDashboardPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    ),
  };
}

describe('AdminDashboardPage (Sprint 4 Analytics)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (adminApi.getSession as any).mockResolvedValue({
      authenticated: true,
      id: 'admin-1',
      email: 'admin@example.com',
      full_name: 'Platform Admin',
      is_staff: true,
      is_superuser: true,
      is_active: true,
      is_email_verified: true,
    });
    (dashboardApi.getOverview as any).mockResolvedValue(BASE_OVERVIEW);
    (dashboardApi.getAllocation as any).mockResolvedValue(BASE_ALLOCATION);
    (dashboardApi.getGrowth as any).mockResolvedValue(BASE_GROWTH);
    (dashboardApi.getMarketDataStatus as any).mockResolvedValue(BASE_MARKET_DATA);
  });

  it('renders platform overview, category allocation, growth chart, distributions, and market-data health', async () => {
    renderDashboardApp();

    await waitFor(() => {
      expect(screen.getByText('Platform Analytics Dashboard')).toBeInTheDocument();
    });

    expect(screen.getByText('Listed Equities')).toBeInTheDocument();
    expect(screen.getByText('Gold & Precious Metals')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Historical Valuation Growth Chart' })).toBeInTheDocument();
    expect(screen.getByText('Aggregate Wealth Tiers')).toBeInTheDocument();
    expect(screen.getByText('User Portfolio Footprint')).toBeInTheDocument();
    expect(screen.getByText('equity_daily_sync')).toBeInTheDocument();
    expect(screen.queryByText(/Demo Data Included/i)).not.toBeInTheDocument();

    expect(dashboardApi.getOverview).toHaveBeenCalledWith({
      demo_mode: 'GENUINE_ONLY',
      reporting_currency: 'INR',
    });
  });

  it('switches dataset scope to COMBINED, currency to USD, and displays demo inclusion warning', async () => {
    (dashboardApi.getOverview as any).mockImplementation(async (params: any) => ({
      ...BASE_OVERVIEW,
      demo_mode: params.demo_mode || 'GENUINE_ONLY',
      includes_demo_data: params.demo_mode === 'COMBINED' || params.demo_mode === 'DEMO_ONLY',
      reporting_currency: params.reporting_currency || 'INR',
      valuation_status: params.demo_mode === 'COMBINED' ? 'PARTIAL_FX' : 'COMPLETE',
      unconverted_holdings_count: params.demo_mode === 'COMBINED' ? 2 : 0,
      missing_fx_currencies: params.demo_mode === 'COMBINED' ? ['JPY'] : [],
      stale_fx_holdings_count: params.demo_mode === 'COMBINED' ? 1 : 0,
      stale_fx_currencies: params.demo_mode === 'COMBINED' ? ['GBP'] : [],
      unverified_valuation_count: params.demo_mode === 'COMBINED' ? 1 : 0,
    }));

    renderDashboardApp();
    await waitFor(() => {
      expect(screen.getByText('Platform Analytics Dashboard')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Dataset Scope'), { target: { value: 'COMBINED' } });
    fireEvent.change(screen.getByLabelText('Reporting Currency'), { target: { value: 'USD' } });

    await waitFor(() => {
      expect(screen.getByText(/Demo Data Included \(COMBINED\)/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Valuation Completeness Status: PARTIAL_FX/i)).toBeInTheDocument();
    expect(screen.getByText(/Unconverted FX: 2 holdings \(JPY\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Fallback FX \(≤7 days old\): 1 holdings \(GBP\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Unverified positive holdings \(lacking valuation snapshot\): 1/i)).toBeInTheDocument();
  });

  it('validates invalid date ranges client-side and applies valid start/end date filters', async () => {
    renderDashboardApp();
    await waitFor(() => {
      expect(screen.getByText('Platform Analytics Dashboard')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Growth Start Date'), { target: { value: '2026-12-10' } });
    fireEvent.change(screen.getByLabelText('Growth End Date'), { target: { value: '2026-11-01' } });
    fireEvent.click(screen.getByRole('button', { name: 'Apply Range' }));

    expect(screen.getByText('Start date cannot be after end date.')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Growth Start Date'), { target: { value: '2026-11-01' } });
    fireEvent.change(screen.getByLabelText('Growth End Date'), { target: { value: '2026-12-01' } });
    fireEvent.click(screen.getByRole('button', { name: 'Apply Range' }));

    await waitFor(() => {
      expect(dashboardApi.getGrowth).toHaveBeenCalledWith({
        demo_mode: 'GENUINE_ONLY',
        reporting_currency: 'INR',
        start_date: '2026-11-01',
        end_date: '2026-12-01',
      });
    });
  });

  it('evicts dashboard and investment history query caches when authorization fails with 403', async () => {
    const { queryClient } = renderDashboardApp();
    await waitFor(() => {
      expect(screen.getByText('Platform Analytics Dashboard')).toBeInTheDocument();
    });

    queryClient.setQueryData(['adminInvestmentTransactions', 'inv-1', 1, 20], { count: 1, results: [] });
    queryClient.setQueryData(['adminInvestmentValuations', 'inv-1', 1, 20], { count: 1, results: [] });
    expect(queryClient.getQueryData(['adminDashboardMarketData'])).toBeDefined();

    (dashboardApi.getOverview as any).mockRejectedValueOnce(
      new ApiClientError('Administrator access denied.', 403)
    );
    (adminApi.getSession as any).mockRejectedValue(
      new ApiClientError('Administrator access denied.', 403)
    );

    fireEvent.change(screen.getByLabelText('Reporting Currency'), { target: { value: 'EUR' } });

    await waitFor(() => {
      expect(queryClient.getQueryData(['adminInvestmentTransactions', 'inv-1', 1, 20])).toBeUndefined();
      expect(queryClient.getQueryData(['adminInvestmentValuations', 'inv-1', 1, 20])).toBeUndefined();
      expect(queryClient.getQueryData(['adminDashboardMarketData'])).toBeUndefined();
    });
  });

  it('clears incompatible placeholder data while switching dashboard currency or dataset scope', async () => {
    renderDashboardApp();
    await waitFor(() => {
      expect(screen.getByText('Platform Analytics Dashboard')).toBeInTheDocument();
    });

    let resolveUsdOverview!: (value: unknown) => void;
    (dashboardApi.getOverview as any).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveUsdOverview = resolve;
        })
    );

    fireEvent.change(screen.getByLabelText('Reporting Currency'), { target: { value: 'USD' } });

    // Incompatible GENUINE_ONLY/INR placeholder values must not linger while USD fetch is pending
    await waitFor(() => {
      expect(dashboardApi.getOverview).toHaveBeenLastCalledWith({
        demo_mode: 'GENUINE_ONLY',
        reporting_currency: 'USD',
      });
    });
    expect(screen.queryByText(/2,850,000|28,50,000/)).not.toBeInTheDocument();

    resolveUsdOverview({
      ...BASE_OVERVIEW,
      reporting_currency: 'USD',
      total_aum: '34000.00',
    });
    expect(await screen.findByText(/34,000/)).toBeInTheDocument();
  });
});
