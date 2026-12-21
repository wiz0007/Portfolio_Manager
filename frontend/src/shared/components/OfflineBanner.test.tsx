import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { OfflineBanner } from './OfflineBanner';

describe('OfflineBanner', () => {
  const originalOnLineDescriptor = Object.getOwnPropertyDescriptor(Navigator.prototype, 'onLine');

  const setOnlineState = (value: boolean) => {
    Object.defineProperty(window.navigator, 'onLine', {
      configurable: true,
      get: () => value,
    });
  };

  afterEach(() => {
    if (originalOnLineDescriptor) {
      Object.defineProperty(Navigator.prototype, 'onLine', originalOnLineDescriptor);
    }
    vi.useRealTimers();
  });

  it('shows offline banner when browser transitions offline and hides when online resumes', () => {
    setOnlineState(true);
    render(<OfflineBanner />);

    expect(screen.queryByRole('status')).not.toBeInTheDocument();

    act(() => {
      setOnlineState(false);
      window.dispatchEvent(new Event('offline'));
    });

    expect(screen.getByRole('status')).toHaveTextContent(/appear to be offline/i);

    act(() => {
      setOnlineState(true);
      window.dispatchEvent(new Event('online'));
    });

    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('renders immediately when initially offline and handles Retry state cleanly', () => {
    vi.useFakeTimers();
    setOnlineState(false);

    render(<OfflineBanner />);
    const retryBtn = screen.getByRole('button', { name: /Retry/i });
    expect(retryBtn).toBeEnabled();

    fireEvent.click(retryBtn);
    expect(retryBtn).toBeDisabled();

    act(() => {
      vi.advanceTimersByTime(300);
    });

    expect(screen.getByRole('button', { name: /Retry/i })).toBeEnabled();
  });
});
