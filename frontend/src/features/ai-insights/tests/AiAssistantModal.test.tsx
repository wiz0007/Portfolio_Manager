import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { AiAssistantModal } from '../components/AiAssistantModal';
import * as aiApi from '../api/aiApi';

vi.mock('../api/aiApi', () => ({
  useAiStatus: vi.fn(),
  useAiExplain: vi.fn(),
}));

describe('AiAssistantModal', () => {
  it('does not render when isOpen is false and makes no AI API calls', () => {
    render(
      <AiAssistantModal
        isOpen={false}
        onClose={vi.fn()}
        portfolioId="p-123"
        portfolioName="My Wealth"
      />
    );

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(aiApi.useAiStatus).not.toHaveBeenCalled();
    expect(aiApi.useAiExplain).not.toHaveBeenCalled();
  });

  it('fails closed to Coming Soon modal without firing AI status or explain requests', () => {
    render(
      <AiAssistantModal
        isOpen={true}
        onClose={vi.fn()}
        portfolioId="p-123"
        portfolioName="My Wealth"
        as_of_date="2025-06-01"
      />
    );

    expect(screen.getByText('AI Explanations Coming Soon')).toBeInTheDocument();
    expect(aiApi.useAiStatus).not.toHaveBeenCalled();
    expect(aiApi.useAiExplain).not.toHaveBeenCalled();
  });
});
