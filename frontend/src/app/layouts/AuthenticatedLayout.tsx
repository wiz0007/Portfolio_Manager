import React, { useCallback, useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  Briefcase,
  BarChart3,
  Eye,
  User,
  Settings,
  LogOut,
  Menu,
  X,
  TrendingUp,
  Globe,
} from 'lucide-react';
import { useCurrentUser, useLogout } from '@/features/authentication/hooks/useAuth';
import { ThemeToggle } from '@/design-system';
import { NotificationBell } from '@/features/notifications';
import styles from './AuthenticatedLayout.module.css';

const SIDEBAR_COLLAPSE_STORAGE_KEY = 'pm_sidebar_collapsed';
const SIDEBAR_WIDTH_STORAGE_KEY = 'pm_sidebar_width';
const DEFAULT_SIDEBAR_WIDTH = 248;
const COLLAPSED_SIDEBAR_WIDTH = 72;
const MIN_EXPANDED_WIDTH = 188;
const MAX_SIDEBAR_WIDTH = 340;
const COLLAPSE_SNAP_THRESHOLD = 130;

const clampSidebarWidth = (value: number): number => {
  if (!Number.isFinite(value)) return DEFAULT_SIDEBAR_WIDTH;
  return Math.min(MAX_SIDEBAR_WIDTH, Math.max(MIN_EXPANDED_WIDTH, Math.round(value)));
};

const NAV_ITEMS = [
  { label: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
  { label: 'Portfolios', path: '/portfolios', icon: Briefcase },
  { label: 'Markets', path: '/markets', icon: Globe },
  { label: 'Analytics', path: '/analytics', icon: BarChart3 },
  { label: 'Watchlist', path: '/watchlist', icon: Eye },
] as const;

const SETTINGS_ITEMS = [
  { label: 'Profile', path: '/settings/profile', icon: User },
  { label: 'Account', path: '/settings/account', icon: Settings },
] as const;

interface SidebarContentProps {
  collapsed?: boolean;
  onCloseMobile?: () => void;
  onNavigate?: () => void;
  user?: {
    full_name?: string;
    email?: string;
  } | null;
  onLogout: () => void;
  isLoggingOut: boolean;
}

const getUserInitial = (user?: { full_name?: string; email?: string } | null): string => {
  const name = user?.full_name?.trim();
  if (name) return name.charAt(0).toUpperCase();
  const email = user?.email?.trim();
  if (email) return email.charAt(0).toUpperCase();
  return 'U';
};

const SidebarContent: React.FC<SidebarContentProps> = React.memo(({
  collapsed = false,
  onCloseMobile,
  onNavigate,
  user,
  onLogout,
  isLoggingOut,
}) => {
  const userInitial = getUserInitial(user);
  const displayName = user?.full_name?.trim() || user?.email?.trim() || 'User';

  const renderLinkGroup = (
    title: string,
    items: ReadonlyArray<{ label: string; path: string; icon: React.ComponentType<{ className?: string }> }>
  ) => (
    <div>
      {!collapsed ? (
        <div className={styles.navGroupTitle}>{title}</div>
      ) : (
        <div className={styles.navGroupDivider} aria-hidden="true" />
      )}
      <nav aria-label={title} className={styles.navList}>
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              onClick={onNavigate}
              title={collapsed ? item.label : undefined}
              aria-label={item.label}
              className={({ isActive }) =>
                [
                  styles.navLink,
                  collapsed ? styles.navLinkCollapsed : '',
                  isActive ? styles.navLinkActive : '',
                ]
                  .filter(Boolean)
                  .join(' ')
              }
            >
              {({ isActive }) => (
                <>
                  {!collapsed && isActive && (
                    <span className={styles.navActiveIndicator} aria-hidden="true" />
                  )}
                  <Icon className={styles.navIcon} aria-hidden="true" />
                  {!collapsed && <span className={styles.navLabel}>{item.label}</span>}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>
    </div>
  );

  return (
    <div className={styles.sidebarInner}>
      {/* Sidebar Header: Brand logo + name cleanly aligned with top navbar */}
      <div
        className={`${styles.sidebarHeader} ${collapsed ? styles.sidebarHeaderCollapsed : ''}`.trim()}
      >
        <NavLink
          to="/dashboard"
          onClick={onNavigate}
          title="Portfolio Manager"
          className={`${styles.brandLink} ${collapsed ? styles.brandLinkCollapsed : ''}`.trim()}
        >
          <div className={styles.brandIcon} aria-hidden="true">
            <TrendingUp className="h-4 w-4" />
          </div>
          {!collapsed && (
            <div className={styles.brandTextWrap}>
              <div className={styles.brandName}>Portfolio Manager</div>
              <div className={styles.brandSub}>Financial Intelligence</div>
            </div>
          )}
        </NavLink>

        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className={styles.mobileCloseBtn}
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Scrollable Nav Items */}
      <div
        className={`${styles.navScroll} ${collapsed ? styles.navScrollCollapsed : ''}`.trim()}
      >
        {renderLinkGroup('Main Menu', NAV_ITEMS)}
        {renderLinkGroup('Settings', SETTINGS_ITEMS)}
      </div>

      {/* Pinned User Footer */}
      <div
        className={`${styles.sidebarFooter} ${collapsed ? styles.sidebarFooterCollapsed : ''}`.trim()}
      >

        <div
          className={`${styles.userRow} ${collapsed ? styles.userRowCollapsed : ''}`.trim()}
        >
          <NavLink
            to="/settings/profile"
            onClick={onNavigate}
            title={displayName}
            aria-label={`Profile: ${displayName}`}
            className={`${styles.userProfileLink} ${collapsed ? styles.userProfileLinkCollapsed : ''}`.trim()}
          >
            <div className={styles.avatarCircle} aria-hidden="true">
              {userInitial}
            </div>
            {!collapsed && (
              <div className={styles.userMeta}>
                <div className={styles.userName}>{displayName}</div>
                {user?.email && <div className={styles.userEmail}>{user.email}</div>}
              </div>
            )}
          </NavLink>

          <button
            type="button"
            onClick={onLogout}
            disabled={isLoggingOut}
            title="Log out"
            aria-label="Log out"
            className={styles.logoutBtn}
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
});

export const AuthenticatedLayout: React.FC = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_COLLAPSE_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [sidebarWidth, setSidebarWidth] = useState<number>(() => {
    try {
      const saved = window.localStorage.getItem(SIDEBAR_WIDTH_STORAGE_KEY);
      return saved ? clampSidebarWidth(Number(saved)) : DEFAULT_SIDEBAR_WIDTH;
    } catch {
      return DEFAULT_SIDEBAR_WIDTH;
    }
  });
  const [isResizing, setIsResizing] = useState(false);

  const sidebarRef = useRef<HTMLElement | null>(null);
  const mobileDrawerRef = useRef<HTMLElement | null>(null);
  const cleanupDragRef = useRef<(() => void) | null>(null);
  const dragRafRef = useRef<number | null>(null);
  const liveCollapsedRef = useRef(sidebarCollapsed);
  const liveWidthRef = useRef(sidebarWidth);

  liveCollapsedRef.current = sidebarCollapsed;
  liveWidthRef.current = sidebarWidth;

  const { data: user } = useCurrentUser();
  const { mutate: logout, isPending: isLoggingOut } = useLogout();
  const navigate = useNavigate();
  const location = useLocation();

  const persistCollapsed = useCallback((nextCollapsed: boolean) => {
    try {
      window.localStorage.setItem(SIDEBAR_COLLAPSE_STORAGE_KEY, String(nextCollapsed));
    } catch {
      // Ignore storage errors in restricted browser contexts
    }
  }, []);

  const persistWidth = useCallback((nextWidth: number) => {
    try {
      window.localStorage.setItem(SIDEBAR_WIDTH_STORAGE_KEY, String(nextWidth));
    } catch {
      // Ignore storage errors in restricted browser contexts
    }
  }, []);

  const toggleSidebarCollapsed = useCallback(() => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      persistCollapsed(next);
      return next;
    });
  }, [persistCollapsed]);

  const handleResizePointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 && event.pointerType === 'mouse') return;
    event.preventDefault();

    cleanupDragRef.current?.();
    const sidebarLeft = sidebarRef.current?.getBoundingClientRect().left ?? 0;
    setIsResizing(true);

    const handlePointerMove = (moveEvent: PointerEvent) => {
      const rawWidth = moveEvent.clientX - sidebarLeft;
      if (!Number.isFinite(rawWidth)) return;
      if (rawWidth < COLLAPSE_SNAP_THRESHOLD) {
        liveCollapsedRef.current = true;
      } else {
        liveCollapsedRef.current = false;
        liveWidthRef.current = clampSidebarWidth(rawWidth);
      }
      if (dragRafRef.current !== null) cancelAnimationFrame(dragRafRef.current);
      dragRafRef.current = requestAnimationFrame(() => {
        dragRafRef.current = null;
        if (liveCollapsedRef.current) {
          setSidebarCollapsed(true);
        } else {
          setSidebarCollapsed(false);
          setSidebarWidth(liveWidthRef.current);
        }
      });
    };

    const stopResize = () => {
      if (dragRafRef.current !== null) {
        cancelAnimationFrame(dragRafRef.current);
        dragRafRef.current = null;
      }
      if (liveCollapsedRef.current) {
        setSidebarCollapsed(true);
      } else {
        setSidebarCollapsed(false);
        setSidebarWidth(liveWidthRef.current);
      }
      setIsResizing(false);
      persistCollapsed(liveCollapsedRef.current);
      if (!liveCollapsedRef.current) {
        persistWidth(liveWidthRef.current);
      }
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', stopResize);
      window.removeEventListener('pointercancel', stopResize);
      cleanupDragRef.current = null;
    };

    cleanupDragRef.current = stopResize;
    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', stopResize);
    window.addEventListener('pointercancel', stopResize);
  };

  const handleResizeKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      toggleSidebarCollapsed();
      return;
    }

    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      if (sidebarCollapsed) return;
      const candidate = sidebarWidth - 16;
      if (candidate < MIN_EXPANDED_WIDTH) {
        setSidebarCollapsed(true);
        persistCollapsed(true);
      } else {
        setSidebarWidth(candidate);
        persistWidth(candidate);
      }
      return;
    }

    if (event.key === 'ArrowRight') {
      event.preventDefault();
      if (sidebarCollapsed) {
        setSidebarCollapsed(false);
        setSidebarWidth(MIN_EXPANDED_WIDTH);
        persistCollapsed(false);
        persistWidth(MIN_EXPANDED_WIDTH);
      } else {
        const nextWidth = clampSidebarWidth(sidebarWidth + 16);
        setSidebarWidth(nextWidth);
        persistWidth(nextWidth);
      }
    }
  };

  useEffect(() => {
    const el = mobileDrawerRef.current as (HTMLElement & { inert: boolean }) | null;
    if (el) {
      el.inert = !mobileMenuOpen;
    }
    if (!mobileMenuOpen) return;

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const handleViewportResize = () => {
      if (window.innerWidth >= 768) {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener('resize', handleViewportResize);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('resize', handleViewportResize);
    };
  }, [mobileMenuOpen]);

  useEffect(() => {
    return () => {
      if (dragRafRef.current !== null) {
        cancelAnimationFrame(dragRafRef.current);
      }
      cleanupDragRef.current?.();
    };
  }, []);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && mobileMenuOpen) {
        setMobileMenuOpen(false);
        return;
      }

      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'b' && !event.shiftKey && !event.altKey) {
        const target = event.target as HTMLElement | null;
        const tag = target?.tagName;
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target?.isContentEditable) {
          return;
        }
        event.preventDefault();
        toggleSidebarCollapsed();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileMenuOpen, toggleSidebarCollapsed]);

  const handleLogout = () => {
    logout(undefined, {
      onSuccess: () => {
        navigate('/login', { replace: true });
      },
    });
  };

  const getPageTitle = () => {
    const currentPath = location.pathname;
    if (currentPath.startsWith('/dashboard')) return 'Dashboard';
    if (currentPath.startsWith('/portfolios/new')) return 'New Portfolio';
    if (currentPath.startsWith('/portfolios')) return 'Portfolios';
    if (currentPath.startsWith('/investments/new')) return 'Add Investment';
    if (currentPath.startsWith('/investments')) return 'Investments';
    if (currentPath.startsWith('/markets')) return 'Market Intelligence';
    if (currentPath.startsWith('/analytics')) return 'Analytics';
    if (currentPath.startsWith('/watchlist')) return 'Watchlist';
    if (currentPath.startsWith('/settings/profile')) return 'Profile';
    if (currentPath.startsWith('/settings/account')) return 'Account';
    return 'Portfolio Manager';
  };

  const userInitial = getUserInitial(user);
  const effectiveSidebarWidth = sidebarCollapsed ? COLLAPSED_SIDEBAR_WIDTH : sidebarWidth;

  return (
    <div className={`${styles.shell} ${isResizing ? styles.shellResizing : ''}`.trim()}>
      {/* Desktop Sidebar */}
      <aside
        ref={sidebarRef}
        data-testid="desktop-sidebar"
        data-collapsed={sidebarCollapsed ? 'true' : 'false'}
        data-resizing={isResizing ? 'true' : 'false'}
        style={{ width: `${effectiveSidebarWidth}px` }}
        className={`${styles.desktopSidebar} ${sidebarCollapsed ? styles.desktopSidebarCollapsed : ''} ${isResizing ? styles.desktopSidebarResizing : ''}`.trim()}
      >
        <SidebarContent
          collapsed={sidebarCollapsed}
          user={user}
          onLogout={handleLogout}
          isLoggingOut={isLoggingOut}
        />

        {/* Drag-to-resize edge handle */}
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize sidebar"
          aria-valuenow={effectiveSidebarWidth}
          aria-valuemin={COLLAPSED_SIDEBAR_WIDTH}
          aria-valuemax={MAX_SIDEBAR_WIDTH}
          tabIndex={0}
          title="Drag to resize sidebar (double-click to toggle)"
          onPointerDown={handleResizePointerDown}
          onDoubleClick={toggleSidebarCollapsed}
          onKeyDown={handleResizeKeyDown}
          className={`${styles.resizeHandle} ${isResizing ? styles.resizeHandleActive : ''}`.trim()}
        />
      </aside>

      {/* Mobile Drawer Overlay */}
      {mobileMenuOpen && (
        <div
          className={styles.mobileOverlay}
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Mobile Sidebar Drawer */}
      <aside
        ref={mobileDrawerRef}
        data-testid="mobile-sidebar"
        data-open={mobileMenuOpen ? 'true' : 'false'}
        aria-hidden={!mobileMenuOpen}
        className={`${styles.mobileDrawer} ${mobileMenuOpen ? styles.mobileDrawerOpen : ''}`.trim()}
      >
        <SidebarContent
          onCloseMobile={() => setMobileMenuOpen(false)}
          onNavigate={() => setMobileMenuOpen(false)}
          user={user}
          onLogout={handleLogout}
          isLoggingOut={isLoggingOut}
        />
      </aside>

      {/* Main Content Viewport */}
      <div className={styles.viewport}>
        {/* Top Navbar: global page title left, compact utility cluster right */}
        <header className={styles.navbar}>
          <div className={styles.navbarLeft}>
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className={styles.mobileMenuBtn}
              aria-label="Open sidebar"
              aria-expanded={mobileMenuOpen}
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <h1 className={styles.pageTitle}>{getPageTitle()}</h1>
          </div>

          <div className={styles.navbarRight}>
            <ThemeToggle variant="compact" />
            <NotificationBell />

            <NavLink
              to="/settings/profile"
              className={styles.navbarProfileLink}
              title="Profile"
            >
              <div className={styles.avatarCircle} aria-hidden="true">
                {userInitial}
              </div>
              {user?.full_name && (
                <span className={styles.navbarUserName}>{user.full_name}</span>
              )}
            </NavLink>
          </div>
        </header>

        {/* Email Verification Pending Banner */}
        {user && user.is_email_verified === false && (
          <div className={styles.verificationBanner}>
            <div className={styles.verificationMsg}>
              <span className={styles.verificationDot} aria-hidden="true" />
              <span>Your email is not verified yet. Check your inbox or request a new verification link.</span>
            </div>
            <NavLink to="/settings/account" className={styles.verificationLink}>
              Verify Email &rarr;
            </NavLink>
          </div>
        )}

        {/* Page Content */}
        <main className={styles.main}>
          <Outlet />
        </main>
      </div>
    </div>
  );
};
