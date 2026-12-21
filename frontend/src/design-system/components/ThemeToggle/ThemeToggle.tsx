import React, { useEffect, useId, useRef, useState } from 'react';
import { Moon, Sun } from 'lucide-react';
import { ThemeTransitionOrigin, useTheme } from '@/app/providers';
import { ThemeToggleProps } from './ThemeToggle.types';
import styles from './ThemeToggle.module.css';

const PULL_TRIGGER_THRESHOLD_PX = 12;
const MAX_PULL_DISTANCE_PX = 22;

export const ThemeToggle: React.FC<ThemeToggleProps> = ({
  className = '',
  variant = 'lamp',
}) => {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === 'dark';
  const uid = useId();
  const glowId = `lampWarmGlow-${uid}`;
  const clipId = `lampCeilingClip-${uid}`;

  const [isPulling, setIsPulling] = useState(false);
  const [dragOffset, setDragOffset] = useState(0);
  const [isDragging, setIsDragging] = useState(false);

  const dragStartYRef = useRef<number | null>(null);
  const dragOffsetRef = useRef(0);
  const isDraggingRef = useRef(false);
  const didDragToggleRef = useRef(false);
  const pullTimerRef = useRef<number | null>(null);
  const dragRafRef = useRef<number | null>(null);
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const bulbRef = useRef<SVGCircleElement | null>(null);

  const getLampOrigin = (): ThemeTransitionOrigin | undefined => {
    const targetEl = bulbRef.current ?? buttonRef.current;
    if (!targetEl) return undefined;
    const rect = targetEl.getBoundingClientRect();
    return {
      x: rect.left + rect.width / 2,
      y: rect.top + rect.height / 2,
    };
  };

  useEffect(() => {
    return () => {
      if (pullTimerRef.current !== null) {
        window.clearTimeout(pullTimerRef.current);
      }
      if (dragRafRef.current !== null) {
        cancelAnimationFrame(dragRafRef.current);
      }
    };
  }, []);

  const triggerPullAnimation = () => {
    if (pullTimerRef.current !== null) {
      window.clearTimeout(pullTimerRef.current);
    }
    setIsPulling(false);
    requestAnimationFrame(() => {
      setIsPulling(true);
    });
    pullTimerRef.current = window.setTimeout(() => {
      setIsPulling(false);
      pullTimerRef.current = null;
    }, 430);
  };

  const resetDragState = (e: React.PointerEvent<HTMLButtonElement>) => {
    isDraggingRef.current = false;
    dragOffsetRef.current = 0;
    dragStartYRef.current = null;
    if (dragRafRef.current !== null) {
      cancelAnimationFrame(dragRafRef.current);
      dragRafRef.current = null;
    }
    setIsDragging(false);
    setDragOffset(0);

    if (e.currentTarget.hasPointerCapture?.(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    dragStartYRef.current = e.clientY;
    dragOffsetRef.current = 0;
    didDragToggleRef.current = false;
    isDraggingRef.current = true;
    setIsDragging(true);
    e.currentTarget.setPointerCapture?.(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!isDraggingRef.current || dragStartYRef.current === null) return;
    const deltaY = Math.max(0, Math.min(MAX_PULL_DISTANCE_PX, e.clientY - dragStartYRef.current));
    dragOffsetRef.current = deltaY;
    if (dragRafRef.current !== null) cancelAnimationFrame(dragRafRef.current);
    dragRafRef.current = requestAnimationFrame(() => {
      dragRafRef.current = null;
      if (isDraggingRef.current) {
        setDragOffset(dragOffsetRef.current);
      }
    });
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!isDraggingRef.current) return;
    const deltaFromEvent =
      dragStartYRef.current !== null && typeof e.clientY === 'number'
        ? Math.max(0, Math.min(MAX_PULL_DISTANCE_PX, e.clientY - dragStartYRef.current))
        : 0;
    const finalOffset = Math.max(dragOffsetRef.current, deltaFromEvent);
    const origin = finalOffset >= PULL_TRIGGER_THRESHOLD_PX ? getLampOrigin() : undefined;
    resetDragState(e);

    if (finalOffset >= PULL_TRIGGER_THRESHOLD_PX) {
      didDragToggleRef.current = true;
      toggleTheme(origin);
    }
  };

  const handlePointerCancel = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!isDraggingRef.current) return;
    resetDragState(e);
  };

  const handleClick = () => {
    // Skip redundant click if pointer drag already toggled on release
    if (didDragToggleRef.current) {
      didDragToggleRef.current = false;
      return;
    }
    triggerPullAnimation();
    toggleTheme(getLampOrigin());
  };

  const actionLabel = isDark ? 'Switch to light mode' : 'Switch to dark mode';

  if (variant === 'compact') {
    return (
      <button
        ref={buttonRef}
        type="button"
        onClick={() => toggleTheme(getLampOrigin())}
        aria-label={actionLabel}
        aria-pressed={!isDark}
        title={actionLabel}
        className={`${styles.compactButton} ${className}`.trim()}
      >
        {isDark ? (
          <Sun className="h-4 w-4" aria-hidden="true" />
        ) : (
          <Moon className="h-4 w-4" aria-hidden="true" />
        )}
      </button>
    );
  }

  const lampOffset = isDragging ? dragOffset * 0.65 : 0;
  const knobExtraOffset = isDragging ? dragOffset * 0.35 : 0;

  const lampTranslateStyle = isDragging
    ? { transform: `translateY(${lampOffset}px)` }
    : undefined;

  const knobTranslateStyle = isDragging
    ? { transform: `translateY(${knobExtraOffset}px)` }
    : undefined;

  return (
    <button
      ref={buttonRef}
      type="button"
      onClick={handleClick}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerCancel}
      aria-label={actionLabel}
      aria-pressed={!isDark}
      title={`Pull lamp cord — ${actionLabel}`}
      className={`${styles.pullCordButton} ${className}`.trim()}
    >
      <svg
        viewBox="0 0 44 62"
        className={styles.lampSvg}
        aria-hidden="true"
      >
        <defs>
          <radialGradient id={glowId} cx="50%" cy="20%" r="75%">
            <stop offset="0%" stopColor="#FDE047" stopOpacity="0.55" />
            <stop offset="55%" stopColor="#F59E0B" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#F59E0B" stopOpacity="0" />
          </radialGradient>
          <clipPath id={clipId}>
            <rect x="-10" y="0" width="64" height="110" />
          </clipPath>
        </defs>

        <g clipPath={`url(#${clipId})`}>
          {/* Moving lamp, stretching suspension cord & pull-knob assembly */}
          <g
            style={lampTranslateStyle}
            className={`${styles.lampAssembly} ${isDragging ? styles.lampAssemblyDragging : ''} ${isPulling ? styles.pulling : ''}`.trim()}
          >
            {/* Upper cord slack hidden above ceiling cap at rest, revealed on downward pull */}
            <line
              x1="22"
              y1="-24"
              x2="22"
              y2="16"
              className={styles.cordLine}
            />

            {/* Ambient light cone in light mode */}
            <polygon
              points="12,26 32,26 42,52 2,52"
              fill={!isDark ? `url(#${glowId})` : 'none'}
              className={!isDark ? styles.lightHalo : styles.lightHaloHidden}
            />

            {/* Glowing / unlit bulb beneath shade */}
            <circle
              ref={bulbRef}
              cx="22"
              cy="27"
              r="3.8"
              className={isDark ? styles.bulbDark : styles.bulbLight}
            />

            {/* Pendant lamp shade */}
            <path
              d="M 17.5 16 L 26.5 16 L 32.5 26.5 L 11.5 26.5 Z"
              strokeLinejoin="round"
              className={isDark ? styles.shadeDark : styles.shadeLight}
            />
            <rect
              x="20"
              y="13.5"
              width="4"
              height="2.5"
              rx="1"
              className={styles.ceilingCap}
            />

            {/* Lower pull chain & weighted handle */}
            <g
              style={knobTranslateStyle}
              className={`${styles.pullKnobGroup} ${isDragging ? styles.pullKnobGroupDragging : ''} ${isPulling ? styles.pullingKnob : ''}`.trim()}
            >
              <line
                x1="22"
                y1="31"
                x2="22"
                y2="46"
                className={styles.cordLine}
              />
              <circle
                cx="22"
                cy="49.5"
                r="3.75"
                className={isDark ? styles.pullBeadDark : styles.pullBeadLight}
              />
            </g>
          </g>
        </g>

        {/* Ceiling mount anchored flush to top edge above clipped cord */}
        <path d="M 13 0 L 31 0 L 28 3.5 L 16 3.5 Z" className={styles.ceilingCap} />
      </svg>
    </button>
  );
};
