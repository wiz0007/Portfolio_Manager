import { apiClient } from '@/services/api/client';
import {
  CreateInvestmentPayload,
  InvestmentDetailItem,
  InvestmentListItem,
  UpdateInvestmentPayload,
} from '../types/investmentApiTypes';

export const investmentApi = {
  async getInvestments(portfolioId?: string, category?: string): Promise<InvestmentListItem[]> {
    const params = new URLSearchParams();
    if (portfolioId) params.append('portfolio_id', portfolioId);
    if (category) params.append('category', category);

    const query = params.toString() ? `?${params.toString()}` : '';
    const url = portfolioId
      ? `/portfolios/${portfolioId}/investments/${query}`
      : `/investments/${query}`;

    return apiClient.get<InvestmentListItem[]>(url);
  },

  async getInvestment(portfolioId: string, id: string): Promise<InvestmentDetailItem> {
    return apiClient.get<InvestmentDetailItem>(`/portfolios/${portfolioId}/investments/${id}/`);
  },

  async createInvestment(payload: CreateInvestmentPayload): Promise<InvestmentDetailItem> {
    const url = `/portfolios/${payload.portfolio}/investments/`;
    return apiClient.post<InvestmentDetailItem>(url, payload);
  },

  async updateInvestment(
    portfolioId: string,
    id: string,
    payload: UpdateInvestmentPayload
  ): Promise<InvestmentDetailItem> {
    return apiClient.patch<InvestmentDetailItem>(
      `/portfolios/${portfolioId}/investments/${id}/`,
      payload
    );
  },

  async deleteInvestment(portfolioId: string, id: string, archive?: boolean): Promise<void> {
    const query = archive ? '?archive=true' : '';
    return apiClient.delete<void>(`/portfolios/${portfolioId}/investments/${id}/${query}`);
  },

  async archiveInvestment(portfolioId: string, id: string): Promise<any> {
    return apiClient.delete<any>(`/portfolios/${portfolioId}/investments/${id}/?archive=true`);
  },

  async getTransactions(investmentId: string): Promise<any[]> {
    return apiClient.get<any[]>(`/investments/${investmentId}/transactions/`);
  },

  async recordTransaction(
    investmentId: string,
    payload: {
      transaction_type: string;
      transaction_date: string;
      units?: number | string;
      price_per_unit?: number | string;
      amount: number | string;
      gross_amount?: number | string;
      fees?: number | string;
      taxes?: number | string;
      notes?: string;
    },
    idempotencyKey?: string
  ): Promise<any> {
    const headers = idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined;
    return apiClient.post<any>(`/investments/${investmentId}/transactions/`, payload, { headers });
  },

  async reverseTransaction(
    investmentId: string,
    transactionId: string,
    reason: string,
    idempotencyKey?: string
  ): Promise<any> {
    const headers = idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined;
    return apiClient.post<any>(
      `/investments/${investmentId}/transactions/${transactionId}/reverse/`,
      { reason },
      { headers }
    );
  },
};
