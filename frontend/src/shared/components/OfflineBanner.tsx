import React, { useEffect, useState } from 'react';
import { WifiOff, RefreshCw } from 'lucide-react';

export const OfflineBanner: React.FC = () => {
  const [isOffline, setIsOffline] = useState<boolean>(() =>
    typeof navigator !== 'undefined' ? navigator.onLine === false : false
  );
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    const handleOnline = () => setIsOffline(false);
    const handleOffline = () => setIsOffline(true);

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  if (!isOffline) return null;

  const handleRetry = () => {
    setChecking(true);
    window.setTimeout(() => {
      setIsOffline(navigator.onLine === false);
      setChecking(false);
      if (navigator.onLine) {
        window.location.reload();
      }
    }, 250);
  };

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-4 left-1/2 -translate-x-1/2 z-[100] flex items-center gap-3 px-4 py-2.5 rounded-xl border border-amber-500/40 bg-theme-surface/95 text-theme-text shadow-xl text-xs max-w-[min(calc(100vw-2rem),28rem)]"
    >
      <WifiOff className="h-4 w-4 text-amber-400 shrink-0" aria-hidden="true" />
      <span className="flex-1 min-w-0">
        You appear to be offline. Cached portfolio views may be outdated.
      </span>
      <button
        type="button"
        onClick={handleRetry}
        disabled={checking}
        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-400 hover:bg-amber-500/25 font-semibold shrink-0 disabled:opacity-50"
      >
        <RefreshCw className={`h-3 w-3 ${checking ? 'animate-spin' : ''}`} aria-hidden="true" />
        <span>Retry</span>
      </button>
    </div>
  );
};
