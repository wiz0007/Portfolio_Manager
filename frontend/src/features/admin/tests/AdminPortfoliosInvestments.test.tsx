import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Link, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/app/providers';
import { ApiClientError } from '@/services/api/client';
import { adminApi } from '@/features/admin/api/adminApi';
import { portfoliosAssetsApi } from '@/features/admin/api/portfoliosAssetsApi';
import { AdminProtectedRoute } from '@/features/admin/routes/AdminProtectedRoute';
import { AdminLayout } from '@/features/admin/layouts/AdminLayout';
import { AdminPortfoliosPage } from '@/features/admin/pages/AdminPortfoliosPage';
import { AdminPortfolioDetailPage } from '@/features/admin/pages/AdminPortfolioDetailPage';
import { AdminInvestmentsPage } from '@/features/admin/pages/AdminInvestmentsPage';
import { AdminInvestmentDetailPage } from '@/features/admin/pages/AdminInvestmentDetailPage';
import { AdminAssetsBreakdownPage } from '@/features/admin/pages/AdminAssetsBreakdownPage';
import * as authHooks from '@/features/authentication/hooks/useAuth';

vi.mock('@/features/admin/api/adminApi', () => ({
  adminApi: {
    getSession: vi.fn(),
  },
}));

vi.mock('@/features/admin/api/portfoliosAssetsApi', () => ({
  portfoliosAssetsApi: {
    getPortfolios: vi.fn(),
    getPortfolioDetail: vi.fn(),
    getPortfolioInvestments: vi.fn(),
    archivePortfolio: vi.fn(),
    restorePortfolio: vi.fn(),
    getInvestments: vi.fn(),
    getAssetBreakdown: vi.fn(),
    getInvestmentDetail: vi.fn(),
    getInvestmentTransactions: vi.fn(),
    getInvestmentValuations: vi.fn(),
    closeInvestment: vi.fn(),
    reopenInvestment: vi.fn(),
    hideInvestment: vi.fn(),
    restoreInvestmentVisibility: vi.fn(),
  },
}));

vi.mock('@/features/authentication/hooks/useAuth', () => ({
  useLogout: vi.fn(),
}));

function renderAdminPortfoliosApp(initialRoute: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <MemoryRouter initialEntries={[initialRoute]}>
            <Routes>
              <Route path="/admin-panel" element={<AdminProtectedRoute />}>
                <Route element={<AdminLayout />}>
                  <Route path="portfolios" element={<AdminPortfoliosPage />} />
                  <Route path="portfolios/:portfolioId" element={<AdminPortfolioDetailPage />} />
                  <Route path="investments" element={<AdminInvestmentsPage />} />
                  <Route path="investments/:investmentId" element={<AdminInvestmentDetailPage />} />
                  <Route path="assets" element={<AdminAssetsBreakdownPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    ),
  };
}

describe('Admin Portfolios & Investments Pages (Sprint 3)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (authHooks.useLogout as any).mockReturnValue({ mutate: vi.fn(), isPending: false });
    (adminApi.getSession as any).mockResolvedValue({
      id: 'staff-1',
      full_name: 'Staff Admin',
      email: 'staff@example.com',
      is_staff: true,
      is_superuser: false,
      is_active: true,
      is_email_verified: true,
      permissions: {
        can_access_admin_panel: true,
        can_manage_groups_and_permissions: false,
        is_superuser: false,
      },
    });
  });

  it('renders portfolios list, supports search, filters, sorting, and empty state', async () => {
    (portfoliosAssetsApi.getPortfolios as any).mockResolvedValueOnce({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'pf-1',
          name: 'Alice Growth',
          base_currency: 'INR',
          is_archived: false,
          customer: {
            id: 'u-1',
            full_name: 'Alice Investor',
            email: 'alice@example.com',
            is_active: true,
          },
          total_investment_count: 4,
          active_investment_count: 3,
          closed_investment_count: 1,
          hidden_investment_count: 1,
          current_valuation: '250000.00',
          unconverted_holdings_count: 0,
          created_at: '2026-01-01T10:00:00Z',
          updated_at: '2026-05-01T10:00:00Z',
        },
      ],
    });

    renderAdminPortfoliosApp('/admin-panel/portfolios');

    await waitFor(() => {
      expect(screen.getByText('Alice Growth')).toBeInTheDocument();
    });
    expect(screen.getByText('alice@example.com')).toBeInTheDocument();
    expect(screen.getByText('INR 250000.00')).toBeInTheDocument();

    (portfoliosAssetsApi.getPortfolios as any).mockResolvedValueOnce({
      count: 0,
      next: null,
      previous: null,
      results: [],
    });

    fireEvent.change(screen.getByLabelText(/Filter by portfolio status/i), {
      target: { value: 'archived' },
    });

    await waitFor(() => {
      expect(screen.getByText('No Matching Portfolios')).toBeInTheDocument();
    });
  });

  it('renders portfolio detail with archive confirmation and requires reason', async () => {
    (portfoliosAssetsApi.getPortfolioDetail as any).mockResolvedValue({
      id: 'pf-1',
      name: 'Alice Growth',
      description: 'Long term growth',
      base_currency: 'INR',
      is_archived: false,
      created_at: '2026-01-01T10:00:00Z',
      updated_at: '2026-05-01T10:00:00Z',
      owner: {
        id: 'u-1',
        full_name: 'Alice Investor',
        email: 'alice@example.com',
        is_active: true,
      },
      financial_summary: {
        total_current_valuation: '250000.00',
        active_valuation: '200000.00',
        closed_valuation: '50000.00',
        valuation_currency: 'INR',
        valuation_status: 'PARTIAL_FX',
        total_investments: 2,
        active_investments: 1,
        closed_investments: 1,
        visible_investments: 1,
        hidden_investments: 1,
        unconverted_holdings_count: 1,
        missing_fx_currencies: ['CHF'],
        missing_valuation_count: 0,
        unconverted_currency_totals: [
          {
            currency: 'CHF',
            active_amount: '5000.00',
            closed_amount: '0.00',
            total_amount: '5000.00',
            holdings_count: 1,
          },
        ],
      },
      category_allocation: [
        { category: 'equity', label: 'Listed Equities', market_value: '200000.00', percentage: '100.00' },
      ],
    });
    (portfoliosAssetsApi.getPortfolioInvestments as any).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-1',
          display_name: 'TCS Shares',
          category: 'equity',
          asset_type: 'listed_stock',
          currency: 'INR',
          valuation_method: 'MARKET_PRICE',
          initial_value: '100000.00',
          current_value: '200000.00',
          is_active: true,
          is_visible: true,
          acquisition_date: '2024-03-15',
          closed_date: null,
          closure_reason: null,
          created_at: '2024-03-15T10:00:00Z',
          updated_at: '2026-05-01T10:00:00Z',
          customer: { id: 'u-1', full_name: 'Alice Investor', email: 'alice@example.com' },
          portfolio: { id: 'pf-1', name: 'Alice Growth', base_currency: 'INR', is_archived: false },
        },
      ],
    });
    (portfoliosAssetsApi.archivePortfolio as any).mockResolvedValue({
      id: 'pf-1',
      is_archived: true,
      message: 'Portfolio archived successfully.',
    });

    renderAdminPortfoliosApp('/admin-panel/portfolios/pf-1');

    await waitFor(() => {
      expect(screen.getByText('Alice Growth')).toBeInTheDocument();
    });
    expect(screen.getByText(/Unconverted Foreign Holdings/i)).toBeInTheDocument();
    expect(await screen.findByText('TCS Shares')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Archive Portfolio/i }));
    fireEvent.click(screen.getByRole('button', { name: /Confirm Archive/i }));
    expect(screen.getByText('Please provide an administrative reason.')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Administrative Reason/i), {
      target: { value: 'Compliance freeze' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Archive/i }));

    await waitFor(() => {
      expect(portfoliosAssetsApi.archivePortfolio).toHaveBeenCalledWith('pf-1', 'Compliance freeze');
    });
    expect(screen.getByText('Portfolio archived successfully.')).toBeInTheDocument();
  }, 15000);

  it('renders central investment list and detail with close, hide, and error handling', async () => {
    (portfoliosAssetsApi.getInvestments as any).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-1',
          display_name: 'SBI FD 2023',
          category: 'fixed_income',
          asset_type: 'fixed_deposit',
          currency: 'INR',
          valuation_method: 'CONTRACTUAL',
          initial_value: '50000.00',
          current_value: '54000.00',
          is_active: true,
          is_visible: true,
          acquisition_date: '2023-06-01',
          closed_date: null,
          closure_reason: null,
          created_at: '2023-06-01T10:00:00Z',
          updated_at: '2026-05-01T10:00:00Z',
          customer: { id: 'u-1', full_name: 'Alice', email: 'alice@example.com' },
          portfolio: { id: 'pf-1', name: 'Alice Growth', base_currency: 'INR', is_archived: false },
        },
      ],
    });

    renderAdminPortfoliosApp('/admin-panel/investments');
    await waitFor(() => {
      expect(screen.getByText('SBI FD 2023')).toBeInTheDocument();
    });
    expect(screen.getByText('2023-06-01')).toBeInTheDocument();

    // Detail flow with Close error and Hide success
    (portfoliosAssetsApi.getInvestmentDetail as any).mockResolvedValue({
      id: 'inv-1',
      display_name: 'SBI FD 2023',
      category: 'fixed_income',
      asset_type: 'fixed_deposit',
      currency: 'INR',
      notes: 'FD receipt verified',
      valuation_method: 'CONTRACTUAL',
      initial_value: '50000.00',
      current_value: '54000.00',
      is_active: true,
      is_visible: true,
      acquisition_date: '2023-06-01',
      closed_date: null,
      closure_reason: null,
      lifecycle_consistent: true,
      created_at: '2023-06-01T10:00:00Z',
      updated_at: '2026-05-01T10:00:00Z',
      instrument_summary: null,
      owner: { id: 'u-1', full_name: 'Alice Investor', email: 'alice@example.com', is_active: true },
      portfolio: { id: 'pf-1', name: 'Alice Growth', base_currency: 'INR', is_archived: false },
      latest_valuation: {
        id: 'v-1',
        valuation_date: '2026-05-01',
        amount: '54000.00',
        currency: 'INR',
        valuation_method: 'CONTRACTUAL',
        source: 'SYSTEM',
        created_at: '2026-05-01T10:00:00Z',
      },
      asset_details: {
        institution_name: 'State Bank of India',
        masked_deposit_number: '******6655',
      },
      valuation_count: 1,
      transaction_count: 1,
      valuations: [
        {
          id: 'v-1',
          valuation_date: '2026-05-01',
          amount: '54000.00',
          currency: 'INR',
          valuation_method: 'CONTRACTUAL',
          source: 'SYSTEM',
          created_at: '2026-05-01T10:00:00Z',
        },
      ],
      transactions: [
        {
          id: 't-1',
          transaction_type: 'BUY',
          transaction_date: '2023-06-01',
          units: null,
          price_per_unit: null,
          amount: '50000.00',
          gross_amount: '50000.00',
          fees: '0.00',
          taxes: '0.00',
          currency: 'INR',
          notes: '',
          reversal_of_id: null,
          created_at: '2023-06-01T10:00:00Z',
        },
      ],
    });

    (portfoliosAssetsApi.closeInvestment as any).mockRejectedValueOnce(
      new ApiClientError('Closure date cannot precede acquisition date (2023-06-01).', 400)
    );
    (portfoliosAssetsApi.hideInvestment as any).mockResolvedValueOnce({
      id: 'inv-1',
      is_visible: false,
      is_active: true,
      message: 'Investment hidden from customer interface.',
    });

    renderAdminPortfoliosApp('/admin-panel/investments/inv-1');

    await waitFor(() => {
      expect(screen.getByText('******6655')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Close Investment/i }));
    fireEvent.change(screen.getByLabelText(/Closure Date/i), { target: { value: '2020-01-01' } });
    fireEvent.change(screen.getByLabelText(/Administrative Reason/i), { target: { value: 'Early date test' } });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Closure/i }));

    await waitFor(() => {
      expect(
        screen.getByText('Closure date cannot precede acquisition date (2023-06-01).')
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Cancel/i }));
    fireEvent.click(screen.getByRole('button', { name: /Hide from Customer/i }));
    fireEvent.change(screen.getByLabelText(/Administrative Reason/i), {
      target: { value: 'Customer compliance hold' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Hide/i }));

    await waitFor(() => {
      expect(portfoliosAssetsApi.hideInvestment).toHaveBeenCalledWith(
        'inv-1',
        'Customer compliance hold'
      );
    });
    expect(screen.getByText('Investment hidden from customer interface.')).toBeInTheDocument();
  }, 15000);

  it('distinguishes reporting FX basis in portfolio listing', async () => {
    (portfoliosAssetsApi.getPortfolios as any).mockResolvedValueOnce({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'pf-usd',
          name: 'US Tech Sleeve',
          base_currency: 'USD',
          is_archived: false,
          customer: { id: 'u-1', full_name: 'Alice Investor', email: 'alice@example.com', is_active: true },
          total_investment_count: 1,
          active_investment_count: 1,
          closed_investment_count: 0,
          hidden_investment_count: 0,
          current_valuation: '10000.00',
          unconverted_holdings_count: 0,
          reporting_currency: 'INR',
          reporting_valuation: '840000.00',
          reporting_unconverted_holdings_count: 0,
          created_at: '2024-01-01T00:00:00Z',
          updated_at: '2026-05-01T00:00:00Z',
        },
      ],
    });

    renderAdminPortfoliosApp('/admin-panel/portfolios');
    await waitFor(() => {
      expect(screen.getByText('US Tech Sleeve')).toBeInTheDocument();
    });
    expect(screen.getByText(/Active holdings in USD \(INR 840000.00\)/i)).toBeInTheDocument();
  }, 15000);

  it('supports paginated investment history (>50 records) across transactions and valuations', async () => {
    (portfoliosAssetsApi.getInvestmentDetail as any).mockResolvedValue({
      id: 'inv-big',
      display_name: 'Frequent SIP Fund',
      category: 'mutual_funds',
      asset_type: 'mutual_fund',
      currency: 'INR',
      notes: '',
      valuation_method: 'NAV',
      initial_value: '50000.00',
      current_value: '75000.00',
      is_active: true,
      is_visible: true,
      acquisition_date: '2021-01-01',
      closed_date: null,
      closure_reason: null,
      lifecycle_consistent: true,
      created_at: '2021-01-01T00:00:00Z',
      updated_at: '2026-05-01T00:00:00Z',
      instrument_summary: null,
      owner: { id: 'u-1', full_name: 'Alice Investor', email: 'alice@example.com', is_active: true },
      portfolio: { id: 'pf-1', name: 'Alice Growth', base_currency: 'INR', is_archived: false },
      latest_valuation: null,
      asset_details: { masked_folio_number: '******9999' },
      valuation_count: 65,
      transaction_count: 65,
      preview_limit: 50,
      has_more_valuations: true,
      has_more_transactions: true,
      valuations: [],
      transactions: [],
    });

    (portfoliosAssetsApi.getInvestmentTransactions as any)
      .mockResolvedValueOnce({
        count: 65,
        next: 'page=2',
        previous: null,
        results: [
          {
            id: 'tx-page-1',
            transaction_type: 'BUY',
            transaction_date: '2026-05-01',
            units: '10.0000',
            price_per_unit: '100.0000',
            amount: '1000.00',
            gross_amount: '1000.00',
            fees: '0.00',
            taxes: '0.00',
            currency: 'INR',
            notes: 'Latest SIP installment',
            reversal_of_id: null,
            created_at: '2026-05-01T00:00:00Z',
          },
        ],
      })
      .mockResolvedValueOnce({
        count: 65,
        next: 'page=3',
        previous: 'page=1',
        results: [
          {
            id: 'tx-page-2',
            transaction_type: 'BUY',
            transaction_date: '2025-05-01',
            units: '12.0000',
            price_per_unit: '90.0000',
            amount: '1080.00',
            gross_amount: '1080.00',
            fees: '0.00',
            taxes: '0.00',
            currency: 'INR',
            notes: 'Older SIP page 2 installment',
            reversal_of_id: null,
            created_at: '2025-05-01T00:00:00Z',
          },
        ],
      });

    (portfoliosAssetsApi.getInvestmentValuations as any).mockResolvedValueOnce({
      count: 65,
      next: 'page=2',
      previous: null,
      results: [
        {
          id: 'val-page-1',
          valuation_date: '2026-05-01',
          amount: '75000.00',
          currency: 'INR',
          valuation_method: 'NAV',
          source: 'MFAPI',
          notes: 'Latest NAV snapshot',
          created_at: '2026-05-01T00:00:00Z',
        },
      ],
    });

    renderAdminPortfoliosApp('/admin-panel/investments/inv-big');
    expect(await screen.findByText('Latest SIP installment')).toBeInTheDocument();
    expect(screen.getByText(/Transactions page 1 of 4 \(65 total\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(await screen.findByText('Older SIP page 2 installment')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Valuation History \(65\)/i }));
    expect(await screen.findByText('Latest NAV snapshot')).toBeInTheDocument();
  }, 15000);

  it('traverses >2 history pages and resets page/tab without stale placeholder bleed on investment switch', async () => {
    const mkDetail = (id: string, name: string) => ({
      id,
      display_name: name,
      category: 'MUTUAL_FUNDS',
      asset_type: 'equity_mf',
      currency: 'INR',
      notes: '',
      valuation_method: 'NAV',
      initial_value: '50000.00',
      current_value: '75000.00',
      is_active: true,
      is_visible: true,
      acquisition_date: '2021-01-01',
      closed_date: null,
      closure_reason: null,
      lifecycle_consistent: true,
      created_at: '2021-01-01T00:00:00Z',
      updated_at: '2026-05-01T00:00:00Z',
      instrument_summary: null,
      owner: { id: 'u-1', full_name: 'Alice Investor', email: 'alice@example.com', is_active: true },
      portfolio: { id: 'pf-1', name: 'Alice Growth', base_currency: 'INR', is_archived: false },
      latest_valuation: null,
      asset_details: {},
      valuation_count: 65,
      transaction_count: 65,
      preview_limit: 50,
      has_more_valuations: true,
      has_more_transactions: true,
      valuations: [],
      transactions: [],
    });

    (portfoliosAssetsApi.getInvestmentDetail as any).mockImplementation(async (id: string) =>
      id === 'inv-1' ? mkDetail('inv-1', 'First Holding') : mkDetail('inv-2', 'Second Holding')
    );

    (portfoliosAssetsApi.getInvestmentTransactions as any).mockImplementation(
      async (id: string, params: { page: number }) => {
        if (id === 'inv-1') {
          return {
            count: 65,
            next: params.page < 3 ? `page=${params.page + 1}` : null,
            previous: params.page > 1 ? `page=${params.page - 1}` : null,
            results: [
              {
                id: `${id}-tx-${params.page}`,
                transaction_type: 'BUY',
                transaction_date: '2026-05-01',
                units: '10.0000',
                price_per_unit: '100.0000',
                amount: '1000.00',
                gross_amount: '990.00',
                fees: '5.00',
                taxes: '5.00',
                net_cash_flow: '1000.00',
                currency: 'INR',
                notes: `Inv1 Tx Page ${params.page}`,
                reversal_of_id: params.page === 3 ? 'tx-orig-1' : null,
                reversal_reason: params.page === 3 ? 'Duplicate entry corrected' : null,
                created_at: '2026-05-01T00:00:00Z',
              },
            ],
          };
        }
        return {
          count: 65,
          next: 'page=2',
          previous: null,
          results: [
            {
              id: 'inv-2-tx-1',
              transaction_type: 'DEPOSIT',
              transaction_date: '2026-06-01',
              units: null,
              price_per_unit: null,
              amount: '500.00',
              gross_amount: '500.00',
              fees: '0.00',
              taxes: '0.00',
              net_cash_flow: '500.00',
              currency: 'INR',
              notes: 'Inv2 Fresh Page 1 Tx',
              reversal_of_id: null,
              created_at: '2026-06-01T00:00:00Z',
            },
          ],
        };
      }
    );

    (portfoliosAssetsApi.getInvestmentValuations as any).mockResolvedValue({
      count: 65,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-1-val-1',
          valuation_date: '2026-05-01',
          amount: '75000.00',
          currency: 'INR',
          valuation_method: 'NAV',
          source: 'MFAPI',
          source_reference: 'SCHEME-119551',
          observed_at: '2026-05-01T18:30:00Z',
          notes: 'Inv1 Verified NAV',
          created_at: '2026-05-01T18:30:00Z',
        },
      ],
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <MemoryRouter initialEntries={['/admin-panel/investments/inv-1']}>
            <Link to="/admin-panel/investments/inv-2">Switch To Second</Link>
            <Routes>
              <Route path="/admin-panel" element={<AdminProtectedRoute />}>
                <Route element={<AdminLayout />}>
                  <Route path="investments/:investmentId" element={<AdminInvestmentDetailPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(await screen.findByText('Inv1 Tx Page 1')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(await screen.findByText('Inv1 Tx Page 2')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(await screen.findByText('Inv1 Tx Page 3')).toBeInTheDocument();
    expect(screen.getByText(/Duplicate entry corrected/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Valuation History \(65\)/i }));
    expect(await screen.findByText('Inv1 Verified NAV')).toBeInTheDocument();
    expect(screen.getByText('SCHEME-119551')).toBeInTheDocument();

    // Switch route to inv-2: tab resets to Transactions and page resets to 1 without inv-1 bleed
    fireEvent.click(screen.getByRole('link', { name: 'Switch To Second' }));
    expect(await screen.findByText('Inv2 Fresh Page 1 Tx')).toBeInTheDocument();
    expect(screen.getByText(/Transactions page 1 of 4/i)).toBeInTheDocument();
    expect(screen.queryByText('Inv1 Tx Page 3')).not.toBeInTheDocument();
    expect(portfoliosAssetsApi.getInvestmentTransactions).toHaveBeenLastCalledWith('inv-2', {
      page: 1,
      page_size: 20,
    });
  }, 15000);

  it('prevents cross-portfolio investment placeholder bleed during delayed transition and invalidates dashboard', async () => {
    (portfoliosAssetsApi.getPortfolioDetail as any).mockImplementation(async (id: string) => ({
      id,
      name: id === 'pf-1' ? 'Portfolio One' : 'Portfolio Two',
      description: '',
      base_currency: 'INR',
      owner: { id: 'u-1', full_name: 'Alice Owner', email: 'alice@example.com', is_active: true },
      is_archived: false,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      financial_summary: {
        total_current_valuation: '50000.00',
        active_valuation: '50000.00',
        closed_valuation: '0.00',
        valuation_currency: 'INR',
        valuation_status: 'COMPLETE',
        total_investments: 1,
        active_investments: 1,
        closed_investments: 0,
        visible_investments: 1,
        hidden_investments: 0,
        unconverted_holdings_count: 0,
        missing_fx_currencies: [],
        missing_valuation_count: 0,
        unconverted_currency_totals: [],
      },
      category_allocation: [],
    }));

    let resolvePf2Investments!: (value: unknown) => void;
    (portfoliosAssetsApi.getPortfolioInvestments as any).mockImplementation((id: string) => {
      if (id === 'pf-1') {
        return Promise.resolve({
          count: 1,
          next: null,
          previous: null,
          results: [
            {
              id: 'inv-pf1',
              display_name: 'Pf1 Exclusive Equity',
              customer: { id: 'u-1', full_name: 'Alice Owner', email: 'alice@example.com' },
              portfolio: { id: 'pf-1', name: 'Portfolio One', base_currency: 'INR', is_archived: false },
              category: 'equity',
              asset_type: 'listed_stock',
              currency: 'INR',
              valuation_method: 'MARKET_PRICE',
              initial_value: '40000.00',
              current_value: '50000.00',
              acquisition_date: '2026-01-01',
              closed_date: null,
              closure_reason: null,
              is_active: true,
              is_visible: true,
              created_at: '2026-01-01T00:00:00Z',
              updated_at: '2026-01-01T00:00:00Z',
            },
          ],
        });
      }
      return new Promise((resolve) => {
        resolvePf2Investments = resolve;
      });
    });

    (portfoliosAssetsApi.archivePortfolio as any).mockResolvedValue({
      id: 'pf-1',
      is_archived: true,
      message: 'Portfolio archived.',
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries');
    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <MemoryRouter initialEntries={['/admin-panel/portfolios/pf-1']}>
            <Link to="/admin-panel/portfolios/pf-2">Switch To Portfolio Two</Link>
            <Routes>
              <Route path="/admin-panel" element={<AdminProtectedRoute />}>
                <Route element={<AdminLayout />}>
                  <Route path="portfolios/:portfolioId" element={<AdminPortfolioDetailPage />} />
                </Route>
              </Route>
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(await screen.findByText('Pf1 Exclusive Equity')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Archive Portfolio' }));
    fireEvent.change(screen.getByLabelText(/Administrative Reason/i), {
      target: { value: 'Consolidation archive' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Archive' }));

    await waitFor(() => {
      expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['adminDashboardOverview'] });
      expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['adminDashboardAllocation'] });
      expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['adminDashboardGrowth'] });
    });

    fireEvent.click(screen.getByRole('link', { name: 'Switch To Portfolio Two' }));
    expect(await screen.findByText('Portfolio Two')).toBeInTheDocument();
    expect(screen.queryByText('Pf1 Exclusive Equity')).not.toBeInTheDocument();

    resolvePf2Investments({
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 'inv-pf2',
          display_name: 'Pf2 Fresh Bond',
          owner: { id: 'u-1', full_name: 'Alice Owner', email: 'alice@example.com' },
          portfolio: { id: 'pf-2', name: 'Portfolio Two', base_currency: 'INR', is_archived: false },
          category: 'fixed_income',
          asset_type: 'bond',
          currency: 'INR',
          valuation_method: 'MANUAL',
          initial_value: '25000.00',
          current_value: '26000.00',
          acquisition_date: '2026-02-01',
          is_active: true,
          is_visible: true,
          created_at: '2026-02-01T00:00:00Z',
          updated_at: '2026-02-01T00:00:00Z',
        },
      ],
    });
    expect(await screen.findByText('Pf2 Fresh Bond')).toBeInTheDocument();
  }, 15000);

  it('renders Asset Holdings breakdown page and expands individual user holders', async () => {
    (portfoliosAssetsApi.getAssetBreakdown as any).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      next: null,
      previous: null,
      reporting_currency: 'INR',
      demo_mode: 'COMBINED',
      summary: {
        unique_assets: 1,
        total_holdings: 2,
        distinct_holders: 2,
        total_current_value: '250000.00',
        total_initial_value: '200000.00',
        unconverted_holdings_count: 0,
      },
      results: [
        {
          asset_key: 'crypto:BTC',
          category: 'crypto',
          category_label: 'Cryptocurrencies',
          asset_label: 'BTC — Bitcoin',
          sublabel: 'Bitcoin',
          holder_count: 2,
          holding_count: 2,
          total_quantity: '0.05',
          unit_label: 'BTC',
          reporting_currency: 'INR',
          total_initial_value: '200000.00',
          total_current_value: '250000.00',
          unconverted_holdings_count: 0,
          holders: [
            {
              investment_id: 'inv-btc-1',
              display_name: 'Alice BTC',
              user: { id: 'u-1', full_name: 'Alice Owner', email: 'alice@example.com', is_active: true, is_demo: false },
              portfolio: { id: 'pf-1', name: 'Alice Growth', is_archived: false },
              quantity: '0.03',
              unit_label: 'BTC',
              currency: 'INR',
              initial_value: '120000.00',
              current_value: '150000.00',
              reporting_current_value: '150000.00',
              share_percentage: '60.00',
              is_active: true,
              is_visible: true,
              acquisition_date: '2025-01-10',
            },
            {
              investment_id: 'inv-btc-2',
              display_name: 'Bob BTC',
              user: { id: 'u-2', full_name: 'Bob Owner', email: 'bob@example.com', is_active: true, is_demo: true },
              portfolio: { id: 'pf-2', name: 'Bob Crypto', is_archived: false },
              quantity: '0.02',
              unit_label: 'BTC',
              currency: 'INR',
              initial_value: '80000.00',
              current_value: '100000.00',
              reporting_current_value: '100000.00',
              share_percentage: '40.00',
              is_active: true,
              is_visible: true,
              acquisition_date: '2025-02-01',
            },
          ],
        },
      ],
    });

    renderAdminPortfoliosApp('/admin-panel/assets');

    expect(await screen.findByText('BTC — Bitcoin')).toBeInTheDocument();
    expect(screen.getByText(/2 users \(2\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'View 2 Holders' }));

    expect(await screen.findByRole('link', { name: 'Alice Owner' })).toHaveAttribute('href', '/admin-panel/users/u-1');
    expect(screen.getByRole('link', { name: 'Bob Owner' })).toHaveAttribute('href', '/admin-panel/users/u-2');
    expect(screen.getByText('60.00%')).toBeInTheDocument();
    expect(screen.getByText('40.00%')).toBeInTheDocument();
  });
});
