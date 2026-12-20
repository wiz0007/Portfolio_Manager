import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { flushSync } from 'react-dom';

export type Theme = 'dark' | 'light';

export interface ThemeTransitionOrigin {
  x: number;
  y: number;
}

export interface ThemeContextValue {
  theme: Theme;
  isDark: boolean;
  setTheme: (theme: Theme) => void;
  toggleTheme: (origin?: ThemeTransitionOrigin) => void;
}

interface ViewTransitionLike {
  ready: Promise<void>;
  finished: Promise<void>;
}

type DocumentWithViewTransition = Document & {
  startViewTransition?: (updateCallback: () => void) => ViewTransitionLike;
};

export const THEME_STORAGE_KEY = 'portfolio-app-theme';
export const DEFAULT_THEME: Theme = 'dark';
const RADIAL_TRANSITION_DURATION_MS = 560;
const RADIAL_TRANSITION_CLASS = 'theme-radial-transition';

export const ThemeContext = createContext<ThemeContextValue | undefined>(undefined);

export interface ThemeProviderProps {
  children: React.ReactNode;
  defaultTheme?: Theme;
}

export const normalizeTheme = (raw: string | null | undefined): Theme => {
  if (!raw) return DEFAULT_THEME;
  if (raw === 'light' || raw === 'theme-ivory-atlas' || raw === 'theme-ivory-emerald') {
    return 'light';
  }
  return 'dark';
};

function applyThemeAttributes(theme: Theme): void {
  try {
    const root = document.documentElement;
    root.setAttribute('data-theme', theme);
    root.setAttribute('data-appearance', theme);
    root.style.colorScheme = theme;

    if (document.body) {
      document.body.setAttribute('data-theme', theme);
      document.body.setAttribute('data-appearance', theme);
    }

    localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Ignore storage/DOM errors
  }
}

export const ThemeProvider: React.FC<ThemeProviderProps> = ({
  children,
  defaultTheme = DEFAULT_THEME,
}) => {
  const [theme, setThemeState] = useState<Theme>(() => {
    try {
      const stored = localStorage.getItem(THEME_STORAGE_KEY);
      if (stored) {
        return normalizeTheme(stored);
      }
    } catch {
      // LocalStorage access might fail in restricted sandboxes
    }
    return defaultTheme;
  });

  const isDark = theme === 'dark';

  useEffect(() => {
    applyThemeAttributes(theme);
  }, [theme]);

  const setTheme = useCallback((newTheme: Theme) => {
    setThemeState(normalizeTheme(newTheme));
  }, []);

  const toggleTheme = useCallback((origin?: ThemeTransitionOrigin) => {
    const nextTheme: Theme = theme === 'dark' ? 'light' : 'dark';
    const doc = document as DocumentWithViewTransition;
    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (
      !origin ||
      prefersReducedMotion ||
      typeof doc.startViewTransition !== 'function' ||
      typeof document.documentElement.animate !== 'function'
    ) {
      setThemeState(nextTheme);
      return;
    }

    const { x, y } = origin;
    const maxRadius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y)
    );

    const root = document.documentElement;
    root.classList.add(RADIAL_TRANSITION_CLASS);

    try {
      const transition = doc.startViewTransition(() => {
        flushSync(() => {
          setThemeState(nextTheme);
          applyThemeAttributes(nextTheme);
        });
      });

      transition.ready
        .then(() => {
          root.animate(
            {
              clipPath: [
                `circle(0px at ${x}px ${y}px)`,
                `circle(${maxRadius}px at ${x}px ${y}px)`,
              ],
            },
            {
              duration: RADIAL_TRANSITION_DURATION_MS,
              easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
              fill: 'both',
              pseudoElement: '::view-transition-new(root)',
            }
          );
        })
        .catch(() => {
          // Ignore transition cancellation errors
        });

      transition.finished
        .finally(() => {
          root.classList.remove(RADIAL_TRANSITION_CLASS);
        })
        .catch(() => {
          root.classList.remove(RADIAL_TRANSITION_CLASS);
        });
    } catch {
      root.classList.remove(RADIAL_TRANSITION_CLASS);
      setThemeState(nextTheme);
    }
  }, [theme]);

  const contextValue: ThemeContextValue = useMemo(
    () => ({
      theme,
      isDark,
      setTheme,
      toggleTheme,
    }),
    [theme, isDark, setTheme, toggleTheme]
  );

  return (
    <ThemeContext.Provider value={contextValue}>
      {children}
    </ThemeContext.Provider>
  );
};

const fallbackContextValue: ThemeContextValue = {
  theme: DEFAULT_THEME,
  isDark: DEFAULT_THEME === 'dark',
  setTheme: () => {},
  toggleTheme: () => {},
};

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    return fallbackContextValue;
  }
  return context;
}

