import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { AnalyticsPage } from '../pages/AnalyticsPage';
import { apiClient } from '@/services/api/client';

vi.mock('@/services/api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

vi.mock('@/features/portfolios/hooks/usePortfolios', () => ({
  usePortfolios: () => ({
    isLoading: false,
    data: [
      {
        id: 'p-1',
        name: 'Core Growth',
        base_currency: 'INR',
        description: '',
        created_at: '2025-12-20T00:00:00Z',
        updated_at: '2026-12-18T00:00:00Z',
      },
      {
        id: 'p-2',
        name: 'Cash Reserve',
        base_currency: 'INR',
        description: '',
        created_at: '2026-06-01T00:00:00Z',
        updated_at: '2026-12-18T00:00:00Z',
      },
    ],
  }),
}));

describe('AnalyticsPage', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    vi.mocked(apiClient.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/analytics/overview/')) {
        return {
          currency: 'INR',
          portfolio_count: 2,
          current_value: '175000.00',
          total_invested_capital: '150000.00',
          current_cost_basis: '150000.00',
          realized_pnl: '0.00',
          unrealized_pnl: '25000.00',
          total_pnl: '25000.00',
          absolute_return_pct: '16.6700',
          xirr_pct: '18.2000',
          xirr_status: 'SUCCESS',
          twr_pct: '16.6700',
          active_holdings_count: 4,
          closed_holdings_count: 0,
          started_investing_at: '2025-12-20',
          weekly_growth: { amount: '2400.00', pct: '1.39', start_date: '2026-12-11', is_partial_period: false },
          monthly_growth: { amount: '6200.00', pct: '3.67', start_date: '2026-11-18', is_partial_period: false },
          annual_growth: { amount: '25000.00', pct: '16.67', start_date: '2025-12-20', is_partial_period: true },
          overall_growth: { amount: '25000.00', pct: '16.67', start_date: '2025-12-20', is_partial_period: false },
          history: [
            {
              date: '2026-12-10',
              market_value: '170000.00',
              invested_capital: '150000.00',
              realized_pnl: '0.00',
              unrealized_pnl: '20000.00',
              total_pnl: '20000.00',
              net_cash_flow_on_date: '0.00',
            },
            {
              date: '2026-12-17',
              market_value: '175000.00',
              invested_capital: '150000.00',
              realized_pnl: '0.00',
              unrealized_pnl: '25000.00',
              total_pnl: '25000.00',
              net_cash_flow_on_date: '0.00',
            },
          ],
          portfolios: [
            {
              portfolio_id: 'p-1',
              portfolio_name: 'Core Growth',
              currency: 'INR',
              started_investing_at: '2025-12-20',
              active_holdings_count: 3,
              closed_holdings_count: 0,
              invested_capital: '100000.00',
              current_value: '125000.00',
              total_pnl: '25000.00',
              overall_growth_pct: '25.00',
              weekly_growth_pct: '1.90',
              weekly_growth_amount: '2400.00',
              monthly_growth_pct: '5.10',
              annual_growth_pct: '25.00',
              xirr_pct: '26.1000',
            },
            {
              portfolio_id: 'p-2',
              portfolio_name: 'Cash Reserve',
              currency: 'INR',
              started_investing_at: '2026-06-01',
              active_holdings_count: 1,
              closed_holdings_count: 0,
              invested_capital: '50000.00',
              current_value: '50000.00',
              total_pnl: '0.00',
              overall_growth_pct: '0.00',
              weekly_growth_pct: '0.00',
              weekly_growth_amount: '0.00',
              monthly_growth_pct: '0.00',
              annual_growth_pct: '0.00',
              xirr_pct: '0.0000',
            },
          ],
          data_completeness: {
            total_holdings: 4,
            active_holdings: 4,
            unvalued_holdings: 0,
            is_complete: true,
            has_cash_flows: true,
          },
        };
      }

      if (url.startsWith('/analytics/allocation/')) {
        return {
          portfolio_id: null,
          currency: 'INR',
          total_market_value: '175000.00',
          by_asset_category: [
            {
              key: 'equity',
              name: 'Listed Equities',
              market_value: '125000.00',
              percentage: '71.43',
              holding_count: 3,
            },
          ],
          by_instrument: [],
        };
      }

      if (url.startsWith('/analytics/benchmarks/')) {
        return [
          { id: 'b-bank', symbol: 'BANKNIFTY', name: 'NIFTY Bank', exchange: 'NSE', currency: 'INR' },
          { id: 'b-nifty', symbol: 'NIFTY50', name: 'NIFTY 50', exchange: 'NSE', currency: 'INR' },
        ];
      }

      if (url.includes('/benchmark-comparison/')) {
        return {
          target_id: 'p-1',
          target_type: 'PORTFOLIO',
          benchmark_id: 'b-nifty',
          benchmark_symbol: 'NIFTY50',
          benchmark_name: 'NIFTY 50',
          start_date: '2026-12-10',
          end_date: '2026-12-17',
          target_total_return_pct: '16.67',
          benchmark_total_return_pct: '12.00',
          excess_return_pct: '4.67',
          points: [
            { date: '2026-12-10', target_value: '100.00', benchmark_value: '100.00', target_raw: '100.00', benchmark_raw: '25000' },
            { date: '2026-12-17', target_value: '116.67', benchmark_value: '112.00', target_raw: '116.67', benchmark_raw: '28000' },
          ],
        };
      }

      if (url.startsWith('/analytics/portfolios/p-1/performance/')) {
        return {
          portfolio_id: 'p-1',
          portfolio_name: 'Core Growth',
          currency: 'INR',
          current_value: '125000.00',
          total_invested_capital: '100000.00',
          current_cost_basis: '100000.00',
          realized_pnl: '0.00',
          unrealized_pnl: '25000.00',
          total_pnl: '25000.00',
          absolute_return_pct: '25.0000',
          cagr_pct: '26.0000',
          xirr_pct: '26.1000',
          xirr_status: 'SUCCESS',
          active_holdings_count: 3,
          closed_holdings_count: 0,
          started_investing_at: '2025-12-20',
          weekly_growth: { amount: '2400.00', pct: '1.90', start_date: '2026-12-11', is_partial_period: false },
          monthly_growth: { amount: '6200.00', pct: '5.10', start_date: '2026-11-18', is_partial_period: false },
          annual_growth: { amount: '25000.00', pct: '25.00', start_date: '2025-12-20', is_partial_period: true },
          overall_growth: { amount: '25000.00', pct: '25.00', start_date: '2025-12-20', is_partial_period: false },
          history: [
            {
              date: '2026-12-17',
              market_value: '125000.00',
              invested_capital: '100000.00',
              realized_pnl: '0.00',
              unrealized_pnl: '25000.00',
              total_pnl: '25000.00',
              net_cash_flow_on_date: '0.00',
            },
          ],
          holdings_summary: [],
          data_completeness: { total_holdings: 3, active_holdings: 3, has_cash_flows: true },
        };
      }

      if (url.startsWith('/analytics/portfolios/p-1/allocation/')) {
        return {
          portfolio_id: 'p-1',
          currency: 'INR',
          total_market_value: '125000.00',
          by_asset_category: [],
          by_instrument: [],
        };
      }

      return {};
    });
  });

  it('displays start date, weekly/monthly/annual/overall growth, left Y-axes, and all portfolios summary', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <AnalyticsPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(
      () => {
        expect(screen.getByText('Combined Portfolio Value')).toBeInTheDocument();
        expect(screen.getByText('Started Investing')).toBeInTheDocument();
        expect(screen.getAllByText('20 Dec 2025').length).toBeGreaterThan(0);
        expect(screen.getByText('+1.39%')).toBeInTheDocument();
        expect(screen.getByText('+3.67%')).toBeInTheDocument();
        expect(screen.getAllByText('+16.67%').length).toBeGreaterThan(0);
        expect(screen.getByLabelText('Chart Y-axis scale')).toBeInTheDocument();
        expect(screen.getByLabelText('Benchmark Y-axis return scale')).toBeInTheDocument();
        expect(screen.getByText('Portfolios Performance')).toBeInTheDocument();
        expect(screen.queryByText(/Normalized Performance \(Base 100\)/i)).not.toBeInTheDocument();
        expect(screen.getByLabelText(/As of/i)).toHaveAttribute('max', expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/));
      },
      { timeout: 5000 }
    );

    // Prefer NIFTY50 instead of BANKNIFTY by default
    expect(apiClient.get).toHaveBeenCalledWith(expect.stringContaining('benchmark_id=b-nifty'));

    // Clicking a portfolio row drills into single portfolio performance
    fireEvent.click(screen.getByText('Cash Reserve', { selector: 'div' }).closest('tr')!);
    expect(screen.getByLabelText('Select portfolio')).toHaveValue('p-2');
  });
});
