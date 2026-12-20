import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Dialog } from './Dialog';

describe('Dialog Component', () => {
  it('renders modal when isOpen is true', () => {
    render(
      <Dialog isOpen={true} onClose={vi.fn()} title="Delete Portfolio">
        Are you sure?
      </Dialog>
    );

    expect(screen.getByRole('dialog')).toBeDefined();
    expect(screen.getByText('Delete Portfolio')).toBeDefined();
    expect(screen.getByText('Are you sure?')).toBeDefined();
  });

  it('calls onClose when close button or Escape is triggered', () => {
    const handleClose = vi.fn();
    render(
      <Dialog isOpen={true} onClose={handleClose} title="Modal Title">
        Content
      </Dialog>
    );

    fireEvent.click(screen.getByRole('button', { name: /close dialog/i }));
    expect(handleClose).toHaveBeenCalledTimes(1);

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(handleClose).toHaveBeenCalledTimes(2);
  });

  it('traps Tab/Shift+Tab focus, locks body scroll, and restores focus on close', () => {
    const outerTrigger = document.createElement('button');
    outerTrigger.textContent = 'Open Modal';
    document.body.appendChild(outerTrigger);
    outerTrigger.focus();
    expect(document.activeElement).toBe(outerTrigger);

    const handleClose = vi.fn();
    const { rerender } = render(
      <Dialog
        isOpen={true}
        onClose={handleClose}
        title="Confirm Action"
        footer={
          <>
            <button type="button">Cancel</button>
            <button type="button">Confirm</button>
          </>
        }
      >
        <input type="text" aria-label="Confirmation input" />
      </Dialog>
    );

    expect(document.body.style.overflow).toBe('hidden');

    const closeBtn = screen.getByRole('button', { name: /close dialog/i });
    const confirmBtn = screen.getByRole('button', { name: 'Confirm' });
    // In JSDOM offsetParent can be null on non-layout elements, so ensure focusable filter checks work cleanly
    Object.defineProperty(closeBtn, 'offsetParent', { value: document.body, configurable: true });
    Object.defineProperty(confirmBtn, 'offsetParent', { value: document.body, configurable: true });

    confirmBtn.focus();
    fireEvent.keyDown(document, { key: 'Tab' });
    expect(document.activeElement).toBe(closeBtn);

    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true });
    expect(document.activeElement).toBe(confirmBtn);

    rerender(
      <Dialog isOpen={false} onClose={handleClose} title="Confirm Action">
        <input type="text" aria-label="Confirmation input" />
      </Dialog>
    );

    expect(document.body.style.overflow).toBe('');
    expect(document.activeElement).toBe(outerTrigger);
    outerTrigger.remove();
  });

  it('keeps autoFocus on child input and closes only top-most stacked dialog on Escape', () => {
    const closeOuter = vi.fn();
    const closeInner = vi.fn();

    const { rerender } = render(
      <Dialog isOpen={true} onClose={closeOuter} title="Outer Modal">
        <input type="text" autoFocus aria-label="Auto focused field" />
      </Dialog>
    );

    expect(document.activeElement).toBe(screen.getByLabelText('Auto focused field'));

    rerender(
      <>
        <Dialog isOpen={true} onClose={closeOuter} title="Outer Modal">
          <input type="text" autoFocus aria-label="Auto focused field" />
        </Dialog>
        <Dialog isOpen={true} onClose={closeInner} title="Inner Modal">
          <button type="button">Inner Button</button>
        </Dialog>
      </>
    );

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(closeInner).toHaveBeenCalledTimes(1);
    expect(closeOuter).not.toHaveBeenCalled();
  });
});

