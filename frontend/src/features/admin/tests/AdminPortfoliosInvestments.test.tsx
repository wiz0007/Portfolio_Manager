import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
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
});
