import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { MarketOverviewPage } from '../pages/MarketOverviewPage';
import { MarketInstrumentDetailPage } from '../pages/MarketInstrumentDetailPage';
import { marketDataApi } from '../api/marketDataApi';
import { MarketOverviewData } from '../types';

vi.mock('../api/marketDataApi', () => ({
  marketDataApi: {
    getMarketOverview: vi.fn(),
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
  equities: [
    {
      id: 'eq-1',
      symbol: 'RELIANCE',
      name: 'Reliance Industries Ltd.',
      asset_class: 'EQUITY',
      exchange: 'NSE',
      price: '1350.00',
      change_amount: '15.00',
      change_percent: '1.12',
      is_synthetic: false,
      timestamp: '2026-11-26T10:00:00Z',
    },
  ],
  mutual_funds: [
    {
      id: 'mf-1',
      symbol: '122639',
      name: 'Parag Parikh Flexi Cap Fund - Direct Plan - Growth',
      asset_class: 'MUTUAL_FUND',
      exchange: 'AMFI',
      price: '94.2590',
      change_amount: '0.7590',
      change_percent: '0.81',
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
  cryptocurrencies: [
    {
      id: 'crypto-1',
      symbol: 'BTC',
      name: 'Bitcoin',
      asset_class: 'CRYPTO',
      exchange: 'CRYPTO',
      price: '8500000.00',
      change_amount: '120000.00',
      change_percent: '1.43',
      is_synthetic: false,
      timestamp: '2026-11-26T12:00:00Z',
      market_cap: '₹168.0T',
      volume_24h: '₹3.5T',
    },
  ],
  is_demo_mode: false,
  demo_notice: '',
};

describe('MarketOverviewPage Crypto and Mutual Funds Integration', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });

    vi.mocked(marketDataApi.getMarketOverview).mockResolvedValue(mockOverview);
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

  it('renders category navigation tabs for Stocks, Mutual Funds, and Cryptocurrencies', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Stocks/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Mutual Funds/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Cryptocurrencies/i })).toBeInTheDocument();
      expect(screen.getByText('RELIANCE')).toBeInTheDocument();
    });

    // Overview list stays focused without embedded chart
    expect(screen.queryByText(/Historical Performance/i)).not.toBeInTheDocument();
  });

  it('switches to Cryptocurrencies tab, renders MCap/Vol metrics, and opens detail page on click', async () => {
    renderComponent();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Cryptocurrencies/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Cryptocurrencies/i }));

    await waitFor(() => {
      expect(screen.getByText('Bitcoin')).toBeInTheDocument();
      expect(screen.getByText('BTC')).toBeInTheDocument();
      expect(screen.getByText('MCap: ₹168.0T')).toBeInTheDocument();
      expect(screen.getByText('Vol: ₹3.5T')).toBeInTheDocument();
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
      expect(screen.getByText('DIRECT')).toBeInTheDocument();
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

  it('renders benchmark indices ticker strip and navigates to index detail page on click', async () => {
    renderComponent();

    const tickerSection = await screen.findByLabelText('Benchmark Indices Ticker');
    expect(tickerSection).toBeInTheDocument();

    const niftyTickerButtons = screen.getAllByRole('button', { name: /NIFTY50/i });
    expect(niftyTickerButtons.length).toBeGreaterThan(0);

    fireEvent.click(niftyTickerButtons[0]);

    await waitFor(() => {
      expect(marketDataApi.getInstrument).toHaveBeenCalledWith('idx-1');
      expect(screen.getByText('Instrument Specifications')).toBeInTheDocument();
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
});
