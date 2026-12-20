import { RefObject, useEffect, useRef } from 'react';

const openDialogStack: symbol[] = [];

export function pushDialogToken(token: symbol): void {
  if (!openDialogStack.includes(token)) {
    openDialogStack.push(token);
  }
}

export function popDialogToken(token: symbol): void {
  const idx = openDialogStack.lastIndexOf(token);
  if (idx !== -1) {
    openDialogStack.splice(idx, 1);
  }
}

export function isTopDialogToken(token: symbol): boolean {
  return openDialogStack.length > 0 && openDialogStack[openDialogStack.length - 1] === token;
}

interface UseDialogA11yOptions {
  isOpen: boolean;
  onClose: () => void;
  containerRef?: RefObject<HTMLElement | null>;
  ready?: boolean;
}

/**
 * Shared accessibility lifecycle for modal overlays:
 * maintains LIFO modal stacking so Escape only closes the top-most dialog,
 * locks body scroll while open, transfers initial focus once ready, and restores focus on close.
 */
export function useDialogA11y({
  isOpen,
  onClose,
  containerRef,
  ready = true,
}: UseDialogA11yOptions): void {
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!isOpen) return;

    const dialogToken = Symbol('dialog');
    pushDialogToken(dialogToken);
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const handleKeyDown = (event: KeyboardEvent) => {
      if (!isTopDialogToken(dialogToken)) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      popDialogToken(dialogToken);
      window.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = prevOverflow;
      if (previousFocusRef.current && typeof previousFocusRef.current.focus === 'function') {
        previousFocusRef.current.focus({ preventScroll: true });
      }
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !ready) return;
    const el = containerRef?.current;
    if (el && !el.contains(document.activeElement)) {
      el.focus({ preventScroll: true });
    }
  }, [isOpen, ready, containerRef]);
}
