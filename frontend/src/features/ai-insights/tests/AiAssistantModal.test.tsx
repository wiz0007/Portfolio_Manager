import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AiAssistantModal } from '../components/AiAssistantModal';
import * as aiApi from '../api/aiApi';

vi.mock('../api/aiApi', () => ({
  useAiStatus: vi.fn(),
  useAiExplain: vi.fn(),
}));

const renderWithProviders = (ui: React.ReactElement) => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      {ui}
    </QueryClientProvider>
  );
};

describe('AiAssistantModal', () => {
  it('does not render when isOpen is false and gates status query', () => {
    (aiApi.useAiStatus as any).mockReturnValue({
      data: { is_configured: true, model: 'gpt-4o-mini', daily_quota: 50 },
    });
    (aiApi.useAiExplain as any).mockReturnValue({
      mutate: vi.fn(),
      reset: vi.fn(),
      isPending: false,
      isError: false,
    });

    renderWithProviders(
      <AiAssistantModal
        isOpen={false}
        onClose={vi.fn()}
        portfolioId="p-123"
        portfolioName="My Wealth"
      />
    );

    expect(screen.queryByText('AI Financial Insights')).not.toBeInTheDocument();
    expect(aiApi.useAiStatus).toHaveBeenCalledWith(false);
  });

  it('renders modal, point-in-time date badge, and unconfigured warning when OpenAI is disabled', () => {
    (aiApi.useAiStatus as any).mockReturnValue({
      data: { is_configured: false, model: 'gpt-4o-mini', daily_quota: 50 },
    });
    (aiApi.useAiExplain as any).mockReturnValue({
      mutate: vi.fn(),
      reset: vi.fn(),
      isPending: false,
      isError: false,
    });

    renderWithProviders(
      <AiAssistantModal
        isOpen={true}
        onClose={vi.fn()}
        portfolioId="p-123"
        portfolioName="My Wealth"
        as_of_date="2025-06-01"
      />
    );

    expect(screen.getByText('AI Financial Insights')).toBeInTheDocument();
    expect(screen.getByText('AI Explanations Inactive')).toBeInTheDocument();
    expect(screen.getByText(/Portfolio: My Wealth/i)).toBeInTheDocument();
    expect(screen.getByText(/as of 2025-06-01/i)).toBeInTheDocument();
    expect(aiApi.useAiStatus).toHaveBeenCalledWith(true);
  });

  it('allows clicking a suggested prompt and triggers mutation with as_of_date and focus_area', () => {
    const mockMutate = vi.fn();
    (aiApi.useAiStatus as any).mockReturnValue({
      data: { is_configured: true, model: 'gpt-4o-mini', daily_quota: 50 },
    });
    (aiApi.useAiExplain as any).mockReturnValue({
      mutate: mockMutate,
      reset: vi.fn(),
      isPending: false,
      isError: false,
    });

    renderWithProviders(
      <AiAssistantModal
        isOpen={true}
        onClose={vi.fn()}
        portfolioId="p-123"
        portfolioName="My Wealth"
        as_of_date="2025-06-01"
      />
    );

    // Select focus area
    const perfChip = screen.getByText('Performance');
    fireEvent.click(perfChip);

    // Click suggested prompt
    const promptBtn = screen.getByText('Explain my return breakdown and overall portfolio growth.');
    fireEvent.click(promptBtn);

    expect(mockMutate).toHaveBeenCalledWith(
      expect.objectContaining({
        portfolio_id: 'p-123',
        question: 'Explain my return breakdown and overall portfolio growth.',
        as_of_date: '2025-06-01',
        focus_area: 'performance',
      }),
      expect.anything()
    );
  });
});
