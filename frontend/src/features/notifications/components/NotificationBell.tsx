import React, { useState, useRef, useEffect } from 'react';
import { Bell, Check, CheckCheck, Clock } from 'lucide-react';
import {
  useNotifications,
  useUnreadNotificationCount,
  useMarkNotificationRead,
  useMarkAllNotificationsRead,
} from '../api/notificationsApi';
import { AppNotification } from '../types';

export const NotificationBell: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const { data: count = 0 } = useUnreadNotificationCount();
  const { data: notifications = [], isLoading } = useNotifications(isOpen);
  const markReadMutation = useMarkNotificationRead();
  const markAllReadMutation = useMarkAllNotificationsRead();

  // Close dropdown on outside click or Escape key
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen]);

  const handleMarkRead = (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    markReadMutation.mutate(id);
  };

  const handleMarkAllRead = (e: React.MouseEvent) => {
    e.stopPropagation();
    markAllReadMutation.mutate();
  };

  const formatTimestamp = (isoStr: string) => {
    try {
      const d = new Date(isoStr);
      const now = new Date();
      const diffMs = now.getTime() - d.getTime();
      const diffMins = Math.floor(diffMs / 60000);
      if (diffMins < 1) return 'Just now';
      if (diffMins < 60) return `${diffMins}m ago`;
      const diffHours = Math.floor(diffMins / 60);
      if (diffHours < 24) return `${diffHours}h ago`;
      return d.toLocaleDateString();
    } catch {
      return isoStr;
    }
  };

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="relative p-2 rounded-lg text-theme-text-muted hover:text-theme-text hover:bg-theme-hover transition-colors"
        aria-label="Open notifications"
        aria-expanded={isOpen}
        aria-haspopup="menu"
        title="Notifications"
      >
        <Bell className="h-5 w-5" />
        {count > 0 && (
          <span className="absolute top-1 right-1 flex h-4 min-w-[16px] px-1 items-center justify-center rounded-full bg-rose-500 text-[10px] font-bold text-white shadow-sm ring-2 ring-theme-surface">
            {count > 99 ? '99+' : count}
          </span>
        )}
      </button>

      {isOpen && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-[min(calc(100vw-2rem),22rem)] rounded-xl border border-theme-border bg-theme-surface shadow-[var(--shadow-dropdown)] z-50 overflow-hidden flex flex-col"
        >
          {/* Header */}
          <div className="flex items-center justify-between px-4 py-3 border-b border-theme-border bg-theme-card/50">
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold text-theme-text">Notifications</span>
              {count > 0 && (
                <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-theme-primary/20 text-theme-primary">
                  {count} unread
                </span>
              )}
            </div>
            {count > 0 && (
              <button
                type="button"
                onClick={handleMarkAllRead}
                disabled={markAllReadMutation.isPending}
                className="text-xs font-semibold text-theme-primary hover:underline flex items-center gap-1 disabled:opacity-50"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                Mark all read
              </button>
            )}
          </div>

          {/* List */}
          <div className="max-h-[380px] overflow-y-auto divide-y divide-theme-border">
            {isLoading ? (
              <div className="p-8 text-center text-xs text-theme-text-muted">
                Loading notifications...
              </div>
            ) : notifications.length === 0 ? (
              <div className="p-8 text-center text-xs text-theme-text-muted">
                <Bell className="h-6 w-6 mx-auto mb-2 opacity-40" />
                No notifications yet. Watchlist price alerts will show up here.
              </div>
            ) : (
              notifications.map((item: AppNotification) => (
                <div
                  key={item.id}
                  className={`p-3.5 transition-colors flex gap-3 text-xs ${
                    item.is_read
                      ? 'bg-transparent text-theme-text-muted'
                      : 'bg-theme-primary/5 text-theme-text hover:bg-theme-primary/10'
                  }`}
                >
                  <div className="shrink-0 mt-0.5">
                    {item.notification_type === 'PRICE_ALERT' ? (
                      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 text-[10px] font-bold">
                        ₹
                      </span>
                    ) : (
                      <span className="flex h-6 w-6 items-center justify-center rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20">
                        <Bell className="h-3 w-3" />
                      </span>
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-1">
                      <span className="font-semibold text-theme-text truncate">{item.title}</span>
                      <span className="text-[10px] text-theme-text-muted shrink-0 flex items-center gap-1">
                        <Clock className="h-2.5 w-2.5" />
                        {formatTimestamp(item.created_at)}
                      </span>
                    </div>
                    <p className="text-[11px] text-theme-text-secondary mt-1 leading-relaxed break-words">
                      {item.message}
                    </p>
<<<<<<< Updated upstream
                    {item.metadata?.instrument_symbol && (
                      <div className="mt-1 flex items-center gap-2 text-[10px] text-theme-text-muted">
                        <span className="font-mono bg-theme-card px-1.5 py-0.5 rounded border border-theme-border">
                          {item.metadata.instrument_symbol}
                        </span>
                        {item.metadata.target_price && (
                          <span>Target: ₹{item.metadata.target_price}</span>
                        )}
                        {item.metadata.observed_price && (
                          <span>Observed: ₹{item.metadata.observed_price}</span>
                        )}
                      </div>
                    )}
=======
                    {(() => {
                      const meta = item.data || item.metadata;
                      const symRaw = meta?.symbol || meta?.instrument_symbol;
                      const sym = symRaw ? String(symRaw) : '';
                      const targetPrice = meta?.target_price != null ? String(meta.target_price) : null;
                      const observedRaw = meta?.current_price ?? meta?.observed_price;
                      const observed = observedRaw != null ? String(observedRaw) : null;
                      if (!sym) return null;
                      return (
                        <div className="mt-1 flex items-center gap-2 text-[10px] text-theme-text-muted">
                          <span className="font-mono bg-theme-card px-1.5 py-0.5 rounded border border-theme-border">
                            {sym}
                          </span>
                          {targetPrice && (
                            <span>Target: ₹{targetPrice}</span>
                          )}
                          {observed && (
                            <span>Observed: ₹{observed}</span>
                          )}
                        </div>
                      );
                    })()}
>>>>>>> Stashed changes
                  </div>
                  {!item.is_read && (
                    <button
                      type="button"
                      onClick={(e) => handleMarkRead(e, item.id)}
                      disabled={markReadMutation.isPending}
                      aria-label="Mark notification as read"
                      className="shrink-0 text-theme-text-muted hover:text-theme-primary p-1 rounded disabled:opacity-50"
                      title="Mark as read"
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};
