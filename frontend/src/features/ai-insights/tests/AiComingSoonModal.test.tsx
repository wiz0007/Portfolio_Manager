import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { AiComingSoonModal } from '../components/AiComingSoonModal';

describe('AiComingSoonModal', () => {
  it('does not render when isOpen is false', () => {
    render(<AiComingSoonModal isOpen={false} onClose={vi.fn()} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('renders accessible dialog with title and description when isOpen is true', () => {
    render(<AiComingSoonModal isOpen={true} onClose={vi.fn()} />);

    const dialog = screen.getByRole('dialog');
    expect(dialog).toBeInTheDocument();
    expect(dialog).toHaveAttribute('aria-modal', 'true');
    expect(screen.getByText('AI Explanations Coming Soon')).toBeInTheDocument();
    expect(screen.getByText(/Financial intelligence enhancements in progress/i)).toBeInTheDocument();
    expect(screen.getByText(/Plain-Language Analytics/i)).toBeInTheDocument();
  });

  it('calls onClose when close icon button is clicked', () => {
    const handleClose = vi.fn();
    render(<AiComingSoonModal isOpen={true} onClose={handleClose} />);

    const closeBtn = screen.getByLabelText('Close dialog');
    fireEvent.click(closeBtn);
    expect(handleClose).toHaveBeenCalledTimes(1);
  });

  it('calls onClose when Understood button is clicked', () => {
    const handleClose = vi.fn();
    render(<AiComingSoonModal isOpen={true} onClose={handleClose} />);

    const understoodBtn = screen.getByRole('button', { name: /understood/i });
    fireEvent.click(understoodBtn);
    expect(handleClose).toHaveBeenCalledTimes(1);
  });

  it('calls onClose when Escape key is pressed', () => {
    const handleClose = vi.fn();
    render(<AiComingSoonModal isOpen={true} onClose={handleClose} />);

    fireEvent.keyDown(window, { key: 'Escape', code: 'Escape' });
    expect(handleClose).toHaveBeenCalledTimes(1);
  });

  it('calls onClose when backdrop is clicked', () => {
    const handleClose = vi.fn();
    render(<AiComingSoonModal isOpen={true} onClose={handleClose} />);

    const backdrop = screen.getByRole('presentation');
    fireEvent.click(backdrop);
    expect(handleClose).toHaveBeenCalledTimes(1);
  });
});
