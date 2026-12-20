import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { MarketInstrumentDetailPage } from '../pages/MarketInstrumentDetailPage';
import { marketDataApi } from '../api/marketDataApi';

vi.mock('../api/marketDataApi', () => ({
  marketDataApi: {
    getMarketOverview: vi.fn(),
    getMarketDirectory: vi.fn(),
    getInstrument: vi.fn(),
    getQuote: vi.fn(),
    getHistory: vi.fn(),
    getSeries: vi.fn(),
    getSeriesVersion: vi.fn(),
  },
}));

vi.mock('@/features/watchlists/hooks/useWatchlist', () => ({
  useWatchlist: () => ({ data: [] }),
  useAddWatchlistItem: () => ({ mutate: vi.fn(), isPending: false }),
  useRemoveWatchlistItem: () => ({ mutate: vi.fn(), isPending: false }),
}));

describe('MarketInstrumentDetailPage request gating', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    vi.mocked(marketDataApi.getQuote).mockResolvedValue({
      instrument_id: 'mf-120716',
      symbol: '120716',
      price: '165.4200',
      provider: 'MFAPI',
      is_synthetic: false,
      currency: 'INR',
      timestamp: '2026-12-16T12:00:00Z',
    });

    vi.mocked(marketDataApi.getHistory).mockResolvedValue({
      instrument_id: 'mf-120716',
      series_id: 'series-mf-1',
      data_version: 1,
      frequency: 'daily',
      price_type: 'NAV',
      currency: 'INR',
      unit: 'UNITS',
      start_date: '2026-09-16',
      end_date: '2026-12-16',
      last_published_at: '2026-12-16T12:00:00Z',
      trust_class: 'VERIFIED_OFFICIAL',
      message: 'OK',
      points: [
        {
          timestamp: '2026-12-16T12:00:00Z',
          price: '165.4200',
          close_price: '165.4200',
          interval: '1D',
          is_synthetic: false,
        },
      ],
    });
  });

  it('waits until instrument resolves before requesting history once with NAV for mutual funds', async () => {
    let resolveInstrument!: (val: Awaited<ReturnType<typeof marketDataApi.getInstrument>>) => void;
    vi.mocked(marketDataApi.getInstrument).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveInstrument = resolve;
        })
    );

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/markets/mf-120716']}>
          <Routes>
            <Route path="/markets/:id" element={<MarketInstrumentDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    );

    // Before instrument loads, getHistory MUST NOT fire a speculative LTP request
    expect(marketDataApi.getHistory).not.toHaveBeenCalled();

    resolveInstrument({
      id: 'mf-120716',
      symbol: '120716',
      name: 'UTI Nifty 50 Index Fund',
      asset_class: 'MUTUAL_FUND',
      exchange: 'AMFI',
      currency: 'INR',
      is_active: true,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    });

    await waitFor(() => {
      expect(screen.getByText('UTI Nifty 50 Index Fund')).toBeInTheDocument();
      expect(marketDataApi.getHistory).toHaveBeenCalledTimes(1);
    });

    expect(marketDataApi.getHistory).toHaveBeenCalledWith(
      'mf-120716',
      expect.objectContaining({ price_type: 'NAV' })
    );
    expect(marketDataApi.getMarketOverview).not.toHaveBeenCalled();
    expect(marketDataApi.getMarketDirectory).not.toHaveBeenCalled();
  });
});
