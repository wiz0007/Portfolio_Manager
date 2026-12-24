import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { MarketOverviewPage } from '../pages/MarketOverviewPage';
import { MarketInstrumentDetailPage } from '../pages/MarketInstrumentDetailPage';
import { marketDataApi } from '../api/marketDataApi';
import { MarketDirectoryResponse, MarketOverviewData } from '../types';

vi.mock('../api/marketDataApi', () => ({
  marketDataApi: {
    getMarketOverview: vi.fn(),
    getMarketDirectory: vi.fn(),
    getInstrument: vi.fn(),
    getQuote: vi.fn(),
    getHistory: vi.fn(),
  },
}));

vi.mock('@/features/watchlists/hooks/useWatchlist', () => ({
  useWatchlist: () => ({ data: [] }),
  useAddWatchlistItem: () => ({ mutate: vi.fn(), isPending: false }),
  useRemoveWatchlistItem: () => ({ mutate: vi.fn(), isPending: false }),
}));

const mockCounts = {
  EQUITY: 532,
  MUTUAL_FUND: 52,
  CRYPTO: 10,
  INDEX: 25,
};

const mockOverview: MarketOverviewData = {
  indices: [
    {
      id: 'idx-1',
      symbol: 'NIFTY50',
      name: 'NIFTY 50 Benchmark',
      asset_class: 'INDEX',
      exchange: 'NSE',
      price: '24500.00',
      change_amount: '120.00',
      change_percent: '0.49',
      is_synthetic: false,
      timestamp: '2026-11-26T10:00:00Z',
    },
  ],
  equities: [],
  mutual_funds: [],
  cryptocurrencies: [],
  movers: {
    '1D': [
      {
        id: 'eq-mover-1',
        symbol: 'TRENT',
        name: 'Trent Ltd.',
        asset_class: 'EQUITY',
        exchange: 'NSE',
        price: '6520.00',
        change_amount: '310.00',
        change_percent: '4.99',
        currency: 'INR',
        timestamp: '2026-12-16T10:00:00Z',
      },
    ],
    '1W': [
      {
        id: 'crypto-1',
        symbol: 'BTC',
        name: 'Bitcoin',
        asset_class: 'CRYPTO',
        exchange: 'CRYPTO',
        price: '8500000.00',
        change_amount: '500000.00',
        change_percent: '6.25',
        currency: 'INR',
        timestamp: '2026-12-16T10:00:00Z',
      },
    ],
    '1M': [],
  },
  counts: mockCounts,
  is_demo_mode: false,
  demo_notice: '',
};

const directoryFixtures: Record<string, MarketDirectoryResponse> = {
  EQUITY: {
    asset_class: 'EQUITY',
    page: 1,
    page_size: 25,
    total: 532,
    total_pages: 22,
    has_next: true,
    has_previous: false,
    counts: mockCounts,
    results: [
      {
        id: 'eq-1',
        symbol: 'RELIANCE',
        name: 'Reliance Industries Ltd.',
        asset_class: 'EQUITY',
        exchange: 'NSE',
        price: '1350.00',
        high_price: '1365.00',
        low_price: '1335.00',
        volume: 1200000,
        monthly_volume: 35000000,
        change_amount: '15.00',
        change_percent: '1.12',
        change_30d_percent: '4.50',
        sector: 'Energy',
        market_cap_category: 'LARGE_CAP',
        is_synthetic: false,
        timestamp: '2026-11-26T10:00:00Z',
      },
    ],
  },
  MUTUAL_FUND: {
    asset_class: 'MUTUAL_FUND',
    page: 1,
    page_size: 25,
    total: 52,
    total_pages: 3,
    has_next: true,
    has_previous: false,
    counts: mockCounts,
    results: [
      {
        id: 'mf-1',
        symbol: '122639',
        name: 'Parag Parikh Flexi Cap Fund - Direct Plan - Growth',
        asset_class: 'MUTUAL_FUND',
        exchange: 'AMFI',
        price: '94.2590',
        change_amount: '0.7590',
        change_percent: '0.81',
        change_30d_percent: '2.15',
        is_synthetic: false,
        timestamp: '2026-11-26T15:30:00Z',
        fund_house: 'PPFAS Mutual Fund',
        plan_type: 'DIRECT',
        option_type: 'GROWTH',
      },
      {
        id: 'mf-2',
        symbol: '999999',
        name: 'Pending Valuation Fund',
        asset_class: 'MUTUAL_FUND',
        exchange: 'AMFI',
        price: null,
        change_amount: null,
        change_percent: null,
        is_synthetic: false,
        timestamp: '2026-11-26T15:30:00Z',
        fund_house: 'Test AMC',
        plan_type: 'REGULAR',
        option_type: 'GROWTH',
      },
    ],
  },
  CRYPTO: {
    asset_class: 'CRYPTO',
    page: 1,
    page_size: 25,
    total: 10,
    total_pages: 1,
    has_next: false,
    has_previous: false,
    counts: mockCounts,
    results: [
      {
        id: 'crypto-1',
        symbol: 'BTC',
        name: 'Bitcoin',
        asset_class: 'CRYPTO',
        exchange: 'CRYPTO',
        price: '8500000.00',
        change_amount: '120000.00',
        change_percent: '1.43',
        change_30d_percent: '8.20',
        is_synthetic: false,
        timestamp: '2026-11-26T12:00:00Z',
        market_cap: '₹168.0T',
        volume_24h: '₹3.5T',
      },
    ],
  },
  INDEX: {
    asset_class: 'INDEX',
    page: 1,
    page_size: 25,
    total: 25,
    total_pages: 1,
    has_next: false,
    has_previous: false,
    counts: mockCounts,
    results: [
      {
        id: 'idx-1',
        symbol: 'NIFTY50',
        name: 'NIFTY 50 Benchmark',
        asset_class: 'INDEX',
        exchange: 'NSE',
        price: '24500.00',
        high_price: '24600.00',
        low_price: '24400.00',
        change_amount: '120.00',
        change_percent: '0.49',
        change_30d_percent: '1.80',
        is_synthetic: false,
        timestamp: '2026-11-26T10:00:00Z',
      },
    ],
  },
};

describe('MarketOverviewPage Paginated Directory and Top Movers Integration', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });

    vi.mocked(marketDataApi.getMarketOverview).mockResolvedValue(mockOverview);
    vi.mocked(marketDataApi.getMarketDirectory).mockImplementation(async ({ asset_class }) => {
      return directoryFixtures[asset_class] ?? directoryFixtures.EQUITY;
    });
    vi.mocked(marketDataApi.getInstrument).mockResolvedValue({
      id: 'eq-1',
      symbol: 'RELIANCE',
      name: 'Reliance Industries Ltd.',
      asset_class: 'EQUITY',
      exchange: 'NSE',
      currency: 'INR',
      is_active: true,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    });
    vi.mocked(marketDataApi.getQuote).mockResolvedValue({
      symbol: 'RELIANCE',
      price: '1350.00',
      open_price: '1335.00',
      high_price: '1355.00',
      low_price: '1330.00',
      volume: 100000,
      change_amount: '15.00',
      change_percent: '1.12',
      provider: 'YAHOO_FINANCE_FEED',
      is_synthetic: false,
      currency: 'INR',
      timestamp: '2026-11-26T10:00:00Z',
    });
    vi.mocked(marketDataApi.getHistory).mockResolvedValue({
      instrument_id: 'eq-1',
      series_id: 's-1',
      data_version: 1,
      frequency: 'daily',
      price_type: 'LTP',
      currency: 'INR',
      unit: 'SHARES',
      start_date: '2026-10-26',
      end_date: '2026-11-26',
      last_published_at: '2026-11-26T10:00:00Z',
      trust_class: 'VERIFIED_OFFICIAL',
      message: 'OK',
      points: [
        {
          timestamp: '2026-11-26T10:00:00Z',
          price: '1350.00',
          close_price: '1350.00',
          interval: '1D',
          is_synthetic: false,
        },
      ],
    });
  });

  const renderComponent = (initialEntries = ['/markets']) =>
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={initialEntries}>
          <Routes>
            <Route path="/markets" element={<MarketOverviewPage />} />
            <Route path="/markets/:id" element={<MarketInstrumentDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    );

  it('renders 4 category tabs with true DB counts and paginates Stocks directory', async () => {
    renderComponent();

    await waitFor(
      () => {
        expect(screen.getByRole('button', { name: /Stocks/i })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Mutual Funds/i })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Cryptocurrencies/i })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Indices/i })).toBeInTheDocument();
        expect(screen.getByText('532')).toBeInTheDocument();
        expect(screen.getByText('RELIANCE')).toBeInTheDocument();
        expect(screen.getByText(/Page 1 of 22/i)).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    fireEvent.click(screen.getByRole('button', { name: /Next/i }));

    await waitFor(() => {
      expect(marketDataApi.getMarketDirectory).toHaveBeenCalledWith(
        expect.objectContaining({ asset_class: 'EQUITY', page: 2 })
      );
    });
  });

  it('switches to Indices and Cryptocurrencies tabs and opens detail page on row click', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Indices/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Indices/i }));
    await waitFor(() => {
      expect(screen.getByText('NIFTY50')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Cryptocurrencies/i }));
    await waitFor(() => {
      expect(screen.getByText('Bitcoin')).toBeInTheDocument();
      expect(screen.getAllByText('₹168.0T').length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getByText('Bitcoin'));

    await waitFor(() => {
      expect(marketDataApi.getInstrument).toHaveBeenCalledWith('crypto-1');
      expect(screen.getByText('Instrument Specifications')).toBeInTheDocument();
    });
  });

  it('switches to Mutual Funds tab, handles null prices safely, and opens detail page on click', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Mutual Funds/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Mutual Funds/i }));

    await waitFor(() => {
      expect(screen.getByText(/Parag Parikh Flexi Cap Fund/i)).toBeInTheDocument();
      expect(screen.getByText('122639')).toBeInTheDocument();
      expect(screen.getAllByText('DIRECT').length).toBeGreaterThan(0);
      expect(screen.getAllByText('GROWTH').length).toBeGreaterThan(0);

      const pendingRow = screen.getByText('Pending Valuation Fund').closest('tr');
      expect(pendingRow).not.toBeNull();
      expect(pendingRow?.textContent).toContain('—');
    });

    fireEvent.click(screen.getByText('122639'));

    await waitFor(() => {
      expect(marketDataApi.getInstrument).toHaveBeenCalledWith('mf-1');
      expect(screen.getByText('Instrument Specifications')).toBeInTheDocument();
    });
  });

  it('renders last week (1W) Top Movers ticker without heading/toggle/refresh controls and opens mover detail page on click', async () => {
    renderComponent();

    const tickerSection = await screen.findByLabelText('Top Movers Ticker');
    expect(tickerSection).toBeInTheDocument();
    expect(screen.queryByText('Top Movers')).not.toBeInTheDocument();
    expect(screen.queryByRole('group', { name: /Mover timeframe/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Refresh market feed/i })).not.toBeInTheDocument();

    expect(screen.getAllByRole('button', { name: /BTC/i }).length).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole('button', { name: /BTC/i })[0]);
    await waitFor(() => {
      expect(marketDataApi.getInstrument).toHaveBeenCalledWith('crypto-1');
    });
  });

  it('redirects ?instrument=<id> deep-link directly to the dedicated instrument detail page', async () => {
    vi.mocked(marketDataApi.getInstrument).mockResolvedValueOnce({
      id: 'mf-1',
      symbol: '120716',
      name: 'UTI Nifty 50 Index Fund',
      asset_class: 'MUTUAL_FUND',
      exchange: 'AMFI',
      currency: 'INR',
      is_active: true,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    });

    renderComponent(['/markets?instrument=mf-1']);

    await waitFor(() => {
      expect(marketDataApi.getInstrument).toHaveBeenCalledWith('mf-1');
      expect(screen.getByText('UTI Nifty 50 Index Fund')).toBeInTheDocument();
      expect(screen.getByLabelText('Chart Y-axis price scale')).toBeInTheDocument();
    });
  });

  it('draws a flat straight line with Y-axis scale on detail page when range has no points and never shows synthetic notice', async () => {
    vi.mocked(marketDataApi.getHistory).mockResolvedValueOnce({
      instrument_id: 'eq-1',
      symbol: 'RELIANCE',
      points: [],
    } as never);

    renderComponent(['/markets/eq-1']);

    await waitFor(() => {
      expect(screen.getByText(/Flat line at last recorded price/i)).toBeInTheDocument();
      expect(screen.getByLabelText('Chart Y-axis price scale')).toBeInTheDocument();
    });
    expect(screen.queryByText(/Synthetic development data/i)).not.toBeInTheDocument();
  });

  it('supports market cap filtering and sorting for Cryptocurrencies and Stocks', async () => {
    renderComponent(['/markets?tab=crypto']);

    await waitFor(() => {
      expect(screen.getByLabelText('Filter by market cap')).toBeInTheDocument();
      expect(screen.getByLabelText('Sort instruments')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Filter by market cap'), { target: { value: 'LARGE_CAP' } });
    await waitFor(() => {
      expect(marketDataApi.getMarketDirectory).toHaveBeenCalledWith(
        expect.objectContaining({
          asset_class: 'CRYPTO',
          market_cap_category: 'LARGE_CAP',
          sort: 'market_cap_desc',
        })
      );
    });

    fireEvent.change(screen.getByLabelText('Sort instruments'), { target: { value: 'market_cap_asc' } });
    await waitFor(() => {
      expect(marketDataApi.getMarketDirectory).toHaveBeenCalledWith(
        expect.objectContaining({
          asset_class: 'CRYPTO',
          sort: 'market_cap_asc',
        })
      );
    });

    fireEvent.click(screen.getByRole('button', { name: /Stocks/i }));
    fireEvent.change(screen.getByLabelText('Filter by market cap'), { target: { value: 'MID_CAP' } });
    await waitFor(() => {
      expect(marketDataApi.getMarketDirectory).toHaveBeenCalledWith(
        expect.objectContaining({
          asset_class: 'EQUITY',
          market_cap_category: 'MID_CAP',
        })
      );
    });
  });

  it('renders Mutual Fund composition, sector breakdown, component filters, and expand toggle on detail page', async () => {
    const manyHoldings = Array.from({ length: 18 }, (_, i) => ({
      name: i === 0 ? 'HDFC Bank Ltd' : i === 16 ? '91 Days T-Bill' : `Stock Holding ${i + 1}`,
      asset_type: i === 16 ? 'DEBT' : 'EQUITY',
      instrument_type: i === 16 ? 'Treasury Bill' : 'Equity',
      sector: i === 16 ? null : 'Financial',
      rating: i === 16 ? 'SOV' : null,
      percentage: Number((10 - i * 0.4).toFixed(2)),
      market_value_cr: 1200.5 - i * 40,
    }));

    vi.mocked(marketDataApi.getInstrument).mockResolvedValueOnce({
      id: 'mf-122639',
      symbol: '122639',
      name: 'Parag Parikh Flexi Cap Fund - Direct Plan - Growth',
      asset_class: 'MUTUAL_FUND',
      exchange: 'AMFI',
      currency: 'INR',
      scheme_code: '122639',
      is_active: true,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
      composition: {
        as_of_date: '2026-11-29',
        fund_house: 'PPFAS Mutual Fund',
        category: 'Equity',
        sub_category: 'Flexi Cap',
        aum_cr: 161562,
        expense_ratio_pct: 0.68,
        total_holdings: 18,
        asset_allocation: [
          { name: 'Equity', percentage: 94.2 },
          { name: 'Debt', percentage: 5.8 },
        ],
        sector_allocation: [{ name: 'Financial', percentage: 31.5 }],
        holdings: manyHoldings,
      },
    });

    renderComponent(['/markets/mf-122639']);

    await waitFor(() => {
      expect(screen.getByLabelText('Mutual Fund Composition')).toBeInTheDocument();
      expect(screen.getByText('Portfolio as of 2026-11-29')).toBeInTheDocument();
      expect(screen.getByText('PPFAS Mutual Fund')).toBeInTheDocument();
      expect(screen.getByText('94.20%')).toBeInTheDocument();
      expect(screen.getByText('HDFC Bank Ltd')).toBeInTheDocument();
    });

    // Initially caps table to 15 items with toggle
    expect(screen.queryByText('91 Days T-Bill')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Show all 18 components/i }));
    expect(screen.getByText('91 Days T-Bill')).toBeInTheDocument();

    // Filter to Debt components only
    fireEvent.click(screen.getByRole('button', { name: /Debt \(1\)/i }));
    expect(screen.getByText('91 Days T-Bill')).toBeInTheDocument();
    expect(screen.queryByText('HDFC Bank Ltd')).not.toBeInTheDocument();
  });
});
