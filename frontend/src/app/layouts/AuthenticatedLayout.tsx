import React, { useEffect, useState } from 'react';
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
  Database,
  Globe,
} from 'lucide-react';
import { useCurrentUser, useLogout } from '@/features/authentication/hooks/useAuth';
import { useHealthCheck } from '@/shared/hooks/useHealth';
import { ThemeToggle } from '@/design-system';
import { NotificationBell } from '@/features/notifications';
import styles from './AuthenticatedLayout.module.css';

const SIDEBAR_COLLAPSE_STORAGE_KEY = 'pm_sidebar_collapsed';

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

type DbStatusState = 'checking' | 'connected' | 'unavailable';

interface DbStatusInfo {
  label: string;
  state: DbStatusState;
}

interface SidebarContentProps {
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  onCloseMobile?: () => void;
  onNavigate?: () => void;
  dbStatus: DbStatusInfo;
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

const SidebarContent: React.FC<SidebarContentProps> = ({
  collapsed = false,
  onToggleCollapse,
  onCloseMobile,
  onNavigate,
  dbStatus,
  user,
  onLogout,
  isLoggingOut,
}) => {
  const userInitial = getUserInitial(user);
  const displayName = user?.full_name?.trim() || user?.email?.trim() || 'User';

  const dbDotClass =
    dbStatus.state === 'connected'
      ? styles.dbDotConnected
      : dbStatus.state === 'checking'
        ? styles.dbDotChecking
        : styles.dbDotUnavailable;

  const dbIconClass =
    dbStatus.state === 'connected'
      ? styles.dbIconConnected
      : dbStatus.state === 'checking'
        ? styles.dbIconChecking
        : styles.dbIconUnavailable;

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
      {/* Sidebar Header: Toggle icon FIRST, then Brand icon + name beside it */}
      <div
        className={`${styles.sidebarHeader} ${collapsed ? styles.sidebarHeaderCollapsed : ''}`.trim()}
      >
        {onToggleCollapse && (
          <button
            type="button"
            onClick={onToggleCollapse}
            title={collapsed ? 'Expand sidebar (Ctrl+B)' : 'Collapse sidebar (Ctrl+B)'}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
            className={`${styles.sidebarToggleBtn} ${collapsed ? styles.sidebarToggleBtnCollapsed : ''}`.trim()}
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </button>
        )}

        {!collapsed && (
          <NavLink
            to="/dashboard"
            onClick={onNavigate}
            title="Portfolio Manager"
            className={styles.brandLink}
          >
            <div className={styles.brandIcon} aria-hidden="true">
              <TrendingUp className="h-4 w-4" />
            </div>
            <div className={styles.brandTextWrap}>
              <div className={styles.brandName}>Portfolio Manager</div>
              <div className={styles.brandSub}>Financial Intelligence</div>
            </div>
          </NavLink>
        )}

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

      {/* Pinned Database & User Footer */}
      <div
        className={`${styles.sidebarFooter} ${collapsed ? styles.sidebarFooterCollapsed : ''}`.trim()}
      >
        <div
          title={dbStatus.label}
          className={`${styles.dbStatusRow} ${collapsed ? styles.dbStatusRowCollapsed : ''}`.trim()}
        >
          <span className={`${styles.dbDot} ${dbDotClass}`} aria-hidden="true" />
          <Database className={`h-3.5 w-3.5 shrink-0 ${dbIconClass}`} aria-hidden="true" />
          {!collapsed && <span className={styles.dbLabel}>{dbStatus.label}</span>}
        </div>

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
};

export const AuthenticatedLayout: React.FC = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_COLLAPSE_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  const { data: user } = useCurrentUser();
  const { mutate: logout, isPending: isLoggingOut } = useLogout();
  const { data: healthData, isError: isHealthError, isLoading: isHealthLoading } = useHealthCheck();
  const navigate = useNavigate();
  const location = useLocation();

  const toggleSidebarCollapsed = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(SIDEBAR_COLLAPSE_STORAGE_KEY, String(next));
      } catch {
        // Ignore storage errors in restricted browser contexts
      }
      return next;
    });
  };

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
  }, [mobileMenuOpen]);

  const getDbStatus = (): DbStatusInfo => {
    if (isHealthLoading) {
      return { label: 'DB: Checking...', state: 'checking' };
    }
    if (isHealthError || healthData?.database !== 'connected') {
      return { label: 'DB: Unavailable', state: 'unavailable' };
    }
    return { label: 'DB: Connected', state: 'connected' };
  };

  const dbStatus = getDbStatus();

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
    if (currentPath.startsWith('/analytics')) return 'Analytics & Insights';
    if (currentPath.startsWith('/watchlist')) return 'Watchlist';
    if (currentPath.startsWith('/settings/profile')) return 'Profile Settings';
    if (currentPath.startsWith('/settings/account')) return 'Account Settings';
    return 'Portfolio Manager';
  };

  const userInitial = getUserInitial(user);

  return (
    <div className={styles.shell}>
      {/* Desktop Sidebar */}
      <aside
        data-testid="desktop-sidebar"
        data-collapsed={sidebarCollapsed ? 'true' : 'false'}
        className={`${styles.desktopSidebar} ${sidebarCollapsed ? styles.desktopSidebarCollapsed : ''}`.trim()}
      >
        <SidebarContent
          collapsed={sidebarCollapsed}
          onToggleCollapse={toggleSidebarCollapsed}
          dbStatus={dbStatus}
          user={user}
          onLogout={handleLogout}
          isLoggingOut={isLoggingOut}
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
        data-testid="mobile-sidebar"
        data-open={mobileMenuOpen ? 'true' : 'false'}
        aria-hidden={!mobileMenuOpen}
        className={`${styles.mobileDrawer} ${mobileMenuOpen ? styles.mobileDrawerOpen : ''}`.trim()}
      >
        <SidebarContent
          onCloseMobile={() => setMobileMenuOpen(false)}
          onNavigate={() => setMobileMenuOpen(false)}
          dbStatus={dbStatus}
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

          {/* Hanging Lamp Theme Switcher */}
          <div className={styles.lampAnchor}>
            <ThemeToggle />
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
