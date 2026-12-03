import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { ThemeProvider } from '@/app/providers';
import { ThemeToggle } from './ThemeToggle';

describe('ThemeToggle Hanging Pull-Cord Component', () => {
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
});
