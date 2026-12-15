import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ThemeProvider } from '@/app/providers';
import { ThemeToggle } from './ThemeToggle';

describe('ThemeToggle Hanging Pull-Cord Component', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    delete (document as { startViewTransition?: unknown }).startViewTransition;
    delete (document.documentElement as { animate?: unknown }).animate;
  });

  it('switches between light and dark themes when pulled/clicked', () => {
    render(
      <ThemeProvider defaultTheme="dark">
        <ThemeToggle />
      </ThemeProvider>
    );

    const pullToLightBtn = screen.getByRole('button', { name: /switch to light mode/i });
    expect(pullToLightBtn).toHaveAttribute('aria-pressed', 'false');

    fireEvent.click(pullToLightBtn);
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    const pullToDarkBtn = screen.getByRole('button', { name: /switch to dark mode/i });
    expect(pullToDarkBtn).toHaveAttribute('aria-pressed', 'true');

    fireEvent.click(pullToDarkBtn);
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
  });

  it('toggles theme when pulled downwards past threshold via pointer drag', () => {
    if (typeof window.PointerEvent === 'undefined') {
      class MockPointerEvent extends MouseEvent {
        pointerId: number;
        pointerType: string;
        constructor(type: string, params: PointerEventInit = {}) {
          super(type, params);
          this.pointerId = params.pointerId ?? 1;
          this.pointerType = params.pointerType ?? 'mouse';
        }
      }
      window.PointerEvent = MockPointerEvent as unknown as typeof PointerEvent;
    }

    render(
      <ThemeProvider defaultTheme="dark">
        <ThemeToggle />
      </ThemeProvider>
    );

    const lampBtn = screen.getByRole('button', { name: /switch to light mode/i });

    fireEvent.pointerDown(lampBtn, { button: 0, pointerType: 'mouse', pointerId: 1, clientY: 10 });
    fireEvent.pointerMove(lampBtn, { pointerId: 1, clientY: 26 });
    fireEvent.pointerUp(lampBtn, { pointerId: 1, clientY: 26 });

    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    // A short drag below threshold does not toggle on pointerUp alone
    fireEvent.pointerDown(lampBtn, { button: 0, pointerType: 'mouse', pointerId: 1, clientY: 10 });
    fireEvent.pointerMove(lampBtn, { pointerId: 1, clientY: 15 });
    fireEvent.pointerUp(lampBtn, { pointerId: 1, clientY: 15 });

    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
  });

  it('triggers a radial clip-path View Transition expanding from the lamp bulb coordinates', async () => {
    const animateMock = vi.fn();
    Object.defineProperty(document.documentElement, 'animate', {
      configurable: true,
      writable: true,
      value: animateMock,
    });

    const startViewTransitionMock = vi.fn((cb: () => void) => {
      cb();
      return {
        ready: Promise.resolve(),
        finished: Promise.resolve(),
      };
    });
    Object.defineProperty(document, 'startViewTransition', {
      configurable: true,
      writable: true,
      value: startViewTransitionMock,
    });

    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({
      left: 1190,
      top: 85,
      width: 8,
      height: 8,
      right: 1198,
      bottom: 93,
      x: 1190,
      y: 85,
      toJSON: () => ({}),
    });

    render(
      <ThemeProvider defaultTheme="dark">
        <ThemeToggle />
      </ThemeProvider>
    );

    fireEvent.click(screen.getByRole('button', { name: /switch to light mode/i }));

    expect(startViewTransitionMock).toHaveBeenCalledTimes(1);
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    await waitFor(() => {
      expect(animateMock).toHaveBeenCalledWith(
        expect.objectContaining({
          clipPath: [
            'circle(0px at 1194px 89px)',
            expect.stringMatching(/^circle\([\d.]+px at 1194px 89px\)$/),
          ],
        }),
        expect.objectContaining({
          pseudoElement: '::view-transition-new(root)',
        })
      );
    });
  });

  it('supports compact inline navbar variant without pull-cord SVG overlap', () => {
    render(
      <ThemeProvider defaultTheme="dark">
        <ThemeToggle variant="compact" />
      </ThemeProvider>
    );

    const compactBtn = screen.getByRole('button', { name: /switch to light mode/i });
    expect(compactBtn).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(compactBtn);
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    expect(screen.getByRole('button', { name: /switch to dark mode/i })).toHaveAttribute(
      'aria-pressed',
      'true'
    );
  });
});
