import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Briefcase,
  Clock,
  RefreshCw,
  Search,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import { EmptyState, ErrorState, LoadingState } from '@/design-system';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { AdminPaginationBar } from '../components/AdminPaginationBar';
import { useAdminActivityLogs, useAdminUserInactivity } from '../hooks/useAdminOperations';
import {
  AdminActivityEvent,
  AdminActivityEventType,
  AdminActivityLogsQueryParams,
  AdminUserInactivityQueryParams,
} from '../types/adminOperations';
import { formatExactTimestamp } from '../utils/formatActivity';

const EVENT_TYPE_OPTIONS: { value: AdminActivityEventType; label: string }[] = [
  { value: 'ALL', label: 'All Activity Events' },
  { value: 'PORTFOLIO_CREATED', label: 'Portfolio Created' },
  { value: 'USER_REGISTERED', label: 'User Joined' },
  { value: 'USER_LOGIN', label: 'User Sign-In' },
  { value: 'USER_LAST_ACTIVE', label: 'User Active Session' },
  { value: 'USER_VERIFIED', label: 'Email Verified' },
  { value: 'USER_INACTIVE_ALERT', label: 'Inactivity Alerts (> 30d)' },
  { value: 'INVESTMENT_CREATED', label: 'Investment Recorded' },
  { value: 'INVESTMENT_CLOSED', label: 'Investment Closed' },
  { value: 'ADMIN_AUDIT', label: 'Admin Security Audits' },
];

const CATEGORY_BADGE_MAP: Record<AdminActivityEvent['category'], string> = {
  PORTFOLIO: 'bg-sky-500/10 text-sky-500',
  USER_PRESENCE: 'bg-emerald-500/10 text-emerald-500',
  INACTIVITY: 'bg-amber-500/10 text-amber-500',
  INVESTMENT: 'bg-indigo-500/10 text-indigo-500',
  SECURITY: 'bg-rose-500/10 text-rose-500',
};

export const AdminActivityLogsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') === 'inactivity' ? 'inactivity' : 'timeline';
  const initialEventType = (searchParams.get('event_type') || 'ALL') as AdminActivityEventType;
  const initialUserId = searchParams.get('user_id') || '';
  const initialPortfolioId = searchParams.get('portfolio_id') || '';

  const [activeTab, setActiveTab] = useState<'timeline' | 'inactivity'>(initialTab);
  const [timelineSearchInput, setTimelineSearchInput] = useState('');
  const [inactivitySearchInput, setInactivitySearchInput] = useState('');

  const [timelineParams, setTimelineParams] = useState<AdminActivityLogsQueryParams>({
    page: 1,
    page_size: 25,
    search: '',
    event_type: initialEventType,
    demo_mode: 'ALL',
    user_id: initialUserId,
    portfolio_id: initialPortfolioId,
    min_inactivity_days: 30,
    include_read_logs: false,
    date_from: '',
    date_to: '',
  });

  const [inactivityParams, setInactivityParams] = useState<AdminUserInactivityQueryParams>({
    page: 1,
    page_size: 25,
    search: '',
    demo_mode: 'ALL',
    min_inactivity_days: 30,
    inactive_only: true,
    ordering: 'most_inactive',
  });

  const timelineQuery = useAdminActivityLogs(timelineParams, activeTab === 'timeline');
  const inactivityQuery = useAdminUserInactivity(inactivityParams, activeTab === 'inactivity');

  const isFetching =
    activeTab === 'timeline' ? timelineQuery.isFetching : inactivityQuery.isFetching;

  const handleRefresh = () => {
    if (activeTab === 'timeline') {
      timelineQuery.refetch();
    } else {
      inactivityQuery.refetch();
    }
  };

  const timelineSummary = timelineQuery.data?.summary;
  const inactivitySummary = inactivityQuery.data?.summary;

  const thresholdDays =
    activeTab === 'timeline'
      ? timelineSummary?.min_inactivity_days ?? timelineParams.min_inactivity_days ?? 30
      : inactivitySummary?.threshold_days ?? inactivityParams.min_inactivity_days ?? 30;

  const inactiveCount =
    activeTab === 'timeline'
      ? timelineSummary?.inactive_over_threshold_count
      : inactivitySummary?.inactive_over_threshold_count;

  const handleTimelineSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setTimelineParams((prev) => ({ ...prev, search: timelineSearchInput.trim(), page: 1 }));
  };

  const handleInactivitySearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setInactivityParams((prev) => ({ ...prev, search: inactivitySearchInput.trim(), page: 1 }));
  };

  const resetTimelineFilters = () => {
    setTimelineSearchInput('');
    setTimelineParams({
      page: 1,
      page_size: 25,
      search: '',
      event_type: 'ALL',
      demo_mode: 'ALL',
      user_id: '',
      portfolio_id: '',
      min_inactivity_days: 30,
      include_read_logs: false,
      date_from: '',
      date_to: '',
    });
  };

  const resetInactivityFilters = () => {
    setInactivitySearchInput('');
    setInactivityParams({
      page: 1,
      page_size: 25,
      search: '',
      demo_mode: 'ALL',
      min_inactivity_days: 30,
      inactive_only: true,
      ordering: 'most_inactive',
    });
  };

  const timelineResults = timelineQuery.data?.results || [];
  const timelineTotalCount = timelineQuery.data?.count || 0;
  const timelineCurrentPage = timelineParams.page || 1;
  const timelineTotalPages = Math.max(
    Math.ceil(timelineTotalCount / (timelineParams.page_size || 25)),
    1
  );

  const inactivityResults = inactivityQuery.data?.results || [];
  const inactivityTotalCount = inactivityQuery.data?.count || 0;
  const inactivityCurrentPage = inactivityParams.page || 1;
  const inactivityTotalPages = Math.max(
    Math.ceil(inactivityTotalCount / (inactivityParams.page_size || 25)),
    1
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">Platform Activity Logs</h2>
          <p className="text-sm text-theme-text-muted">
            Track when portfolios were created, when users were active, and flag accounts inactive for more than {thresholdDays} days.
          </p>
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={handleRefresh} disabled={isFetching}>
          <RefreshCw className={`h-4 w-4 mr-1.5 ${isFetching ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="rounded-xl border border-theme-border bg-theme-surface p-4">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Inactive Users (&gt; {thresholdDays}d)</span>
            <Clock className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-2 text-2xl font-bold text-amber-500">
            {inactiveCount !== undefined ? inactiveCount : '—'}
          </div>
          <button
            type="button"
            onClick={() => {
              setActiveTab('inactivity');
              setInactivityParams((prev) => ({ ...prev, inactive_only: true, page: 1 }));
            }}
            className="mt-1 text-xs font-medium text-theme-primary hover:underline"
          >
            Inspect inactive accounts →
          </button>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-surface p-4">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Portfolios Created</span>
            <Briefcase className="h-4 w-4 text-sky-500" />
          </div>
          <div className="mt-2 text-2xl font-bold text-theme-text">
            {timelineSummary?.portfolios_created_total ?? '—'}
          </div>
          <button
            type="button"
            onClick={() => {
              setActiveTab('timeline');
              setTimelineParams((prev) => ({ ...prev, event_type: 'PORTFOLIO_CREATED', page: 1 }));
            }}
            className="mt-1 text-xs font-medium text-theme-primary hover:underline"
          >
            Filter portfolio creations →
          </button>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-surface p-4">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>Active in Last 7 Days</span>
            <UserCheck className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-2 text-2xl font-bold text-theme-text">
            {timelineSummary?.active_last_7d_count ??
              inactivitySummary?.active_within_threshold_count ??
              '—'}
          </div>
          <p className="mt-1 text-xs text-theme-text-muted">
            Users within normal activity window
          </p>
        </div>

        <div className="rounded-xl border border-theme-border bg-theme-surface p-4">
          <div className="flex items-center justify-between text-xs text-theme-text-muted">
            <span>{activeTab === 'timeline' ? 'Matching Timeline Events' : 'Users Evaluated'}</span>
            <Activity className="h-4 w-4 text-theme-primary" />
          </div>
          <div className="mt-2 text-2xl font-bold text-theme-text">
            {activeTab === 'timeline'
              ? timelineSummary?.total_events ?? '—'
              : inactivitySummary?.total_users_evaluated ?? '—'}
          </div>
          <p className="mt-1 text-xs text-theme-text-muted">
            Only accounts &gt; {thresholdDays}d show inactivity alerts
          </p>
        </div>
      </div>

      {/* Mode Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-theme-border pb-2" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'timeline'}
          onClick={() => setActiveTab('timeline')}
          className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'timeline'
              ? 'bg-theme-primary text-white'
              : 'bg-theme-surface text-theme-text-muted hover:text-theme-text'
          }`}
        >
          Activity Timeline
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'inactivity'}
          onClick={() => setActiveTab('inactivity')}
          className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'inactivity'
              ? 'bg-theme-primary text-white'
              : 'bg-theme-surface text-theme-text-muted hover:text-theme-text'
          }`}
        >
          Inactivity (&gt; 30d) &amp; User Presence
        </button>
      </div>

      {activeTab === 'timeline' && (
        <div className="space-y-4">
          <div className="rounded-xl border border-theme-border bg-theme-surface p-4 space-y-3">
            <form onSubmit={handleTimelineSearchSubmit} className="flex flex-col sm:flex-row gap-2">
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-theme-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  aria-label="Search activity logs"
                  value={timelineSearchInput}
                  onChange={(e) => setTimelineSearchInput(e.target.value)}
                  placeholder="Search user name, email, portfolio name, investment, or audit action..."
                  className="w-full rounded-lg border border-theme-border bg-theme-card pl-9 pr-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
                />
              </div>
              <Button type="submit" variant="primary" size="sm">
                Search
              </Button>
            </form>

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Filter by event type"
                value={timelineParams.event_type || 'ALL'}
                onChange={(e) =>
                  setTimelineParams((prev) => ({
                    ...prev,
                    event_type: e.target.value as AdminActivityEventType,
                    page: 1,
                  }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                {EVENT_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by account type"
                value={timelineParams.demo_mode || 'ALL'}
                onChange={(e) =>
                  setTimelineParams((prev) => ({
                    ...prev,
                    demo_mode: e.target.value as 'ALL' | 'GENUINE' | 'DEMO',
                    page: 1,
                  }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                <option value="ALL">Users: All</option>
                <option value="GENUINE">Users: Genuine</option>
                <option value="DEMO">Users: Demo</option>
              </select>

              <select
                aria-label="Inactivity threshold days"
                value={timelineParams.min_inactivity_days || 30}
                onChange={(e) =>
                  setTimelineParams((prev) => ({
                    ...prev,
                    min_inactivity_days: Number(e.target.value),
                    page: 1,
                  }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                <option value={30}>Inactivity Window: &gt; 30 days</option>
                <option value={60}>Inactivity Window: &gt; 60 days</option>
                <option value={90}>Inactivity Window: &gt; 90 days</option>
                <option value={180}>Inactivity Window: &gt; 180 days</option>
              </select>

              <label className="flex items-center gap-1.5 text-xs text-theme-text-muted">
                <input
                  type="checkbox"
                  checked={Boolean(timelineParams.include_read_logs)}
                  onChange={(e) =>
                    setTimelineParams((prev) => ({
                      ...prev,
                      include_read_logs: e.target.checked,
                      page: 1,
                    }))
                  }
                  className="rounded border-theme-border"
                />
                <span>Include Read Audits</span>
              </label>

              <label className="flex items-center gap-1.5 text-xs text-theme-text-muted">
                <span>From</span>
                <input
                  type="date"
                  aria-label="Activity date from"
                  value={timelineParams.date_from || ''}
                  onChange={(e) =>
                    setTimelineParams((prev) => ({ ...prev, date_from: e.target.value, page: 1 }))
                  }
                  className="rounded-lg border border-theme-border bg-theme-card px-2 py-1 text-xs text-theme-text"
                />
              </label>

              <label className="flex items-center gap-1.5 text-xs text-theme-text-muted">
                <span>To</span>
                <input
                  type="date"
                  aria-label="Activity date to"
                  value={timelineParams.date_to || ''}
                  onChange={(e) =>
                    setTimelineParams((prev) => ({ ...prev, date_to: e.target.value, page: 1 }))
                  }
                  className="rounded-lg border border-theme-border bg-theme-card px-2 py-1 text-xs text-theme-text"
                />
              </label>

              {(timelineParams.search ||
                timelineParams.event_type !== 'ALL' ||
                timelineParams.demo_mode !== 'ALL' ||
                timelineParams.user_id ||
                timelineParams.portfolio_id ||
                timelineParams.min_inactivity_days !== 30 ||
                timelineParams.include_read_logs ||
                timelineParams.date_from ||
                timelineParams.date_to) && (
                <Button type="button" variant="ghost" size="sm" onClick={resetTimelineFilters}>
                  Reset
                </Button>
              )}
            </div>
          </div>

          {timelineQuery.isLoading && <LoadingState message="Loading activity timeline..." />}

          {timelineQuery.isError && (
            <ErrorState
              title="Unable to Load Activity Logs"
              message={
                timelineQuery.error instanceof ApiClientError
                  ? timelineQuery.error.message
                  : 'An error occurred while loading platform activity logs.'
              }
              onRetry={() => timelineQuery.refetch()}
            />
          )}

          {!timelineQuery.isLoading && !timelineQuery.isError && timelineResults.length === 0 && (
            <EmptyState
              title="No Matching Activity"
              description="No timeline events matched your current filters."
              icon={<Activity className="h-8 w-8 text-theme-text-muted" />}
            />
          )}

          {!timelineQuery.isLoading && !timelineQuery.isError && timelineResults.length > 0 && (
            <div className="space-y-4">
              <div className="divide-y divide-theme-border rounded-xl border border-theme-border bg-theme-surface">
                {timelineResults.map((ev) => (
                  <div key={ev.id} className="p-4 flex flex-col sm:flex-row sm:items-start gap-3">
                    <div className="flex-1 min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            CATEGORY_BADGE_MAP[ev.category] || 'bg-slate-500/10 text-theme-text-muted'
                          }`}
                        >
                          {ev.category === 'INACTIVITY' && <AlertTriangle className="h-3 w-3" />}
                          {ev.category === 'SECURITY' && <ShieldCheck className="h-3 w-3" />}
                          {ev.event_type}
                        </span>
                        <span className="font-semibold text-sm text-theme-text">{ev.title}</span>
                        {ev.user_inactivity?.is_inactive_alert &&
                          ev.user_inactivity.inactivity_period_label && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-500">
                              <Clock className="h-3 w-3" />
                              {ev.user_inactivity.inactivity_period_label}
                            </span>
                          )}
                      </div>

                      <p className="text-xs text-theme-text-muted">{ev.description}</p>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
                        {ev.user && (
                          <Link
                            to={`/admin-panel/users/${ev.user.id}`}
                            className="font-medium text-theme-primary hover:underline"
                          >
                            User: {ev.user.full_name || ev.user.email}
                          </Link>
                        )}
                        {ev.portfolio && (
                          <Link
                            to={`/admin-panel/portfolios/${ev.portfolio.id}`}
                            className="font-medium text-theme-primary hover:underline"
                          >
                            Portfolio: {ev.portfolio.name}
                          </Link>
                        )}
                        {ev.investment && (
                          <Link
                            to={`/admin-panel/investments/${ev.investment.id}`}
                            className="font-medium text-theme-primary hover:underline"
                          >
                            Holding: {ev.investment.display_name}
                          </Link>
                        )}
                      </div>
                    </div>

                    <div className="text-xs text-theme-text-muted sm:text-right whitespace-nowrap">
                      {formatExactTimestamp(ev.occurred_at)}
                    </div>
                  </div>
                ))}
              </div>

              <AdminPaginationBar
                currentPage={timelineCurrentPage}
                totalPages={timelineTotalPages}
                totalCount={timelineTotalCount}
                itemLabel="events"
                hasPrevious={Boolean(timelineQuery.data?.previous)}
                hasNext={Boolean(timelineQuery.data?.next)}
                onPageChange={(nextPage) =>
                  setTimelineParams((prev) => ({ ...prev, page: nextPage }))
                }
              />
            </div>
          )}
        </div>
      )}

      {activeTab === 'inactivity' && (
        <div className="space-y-4">
          <div className="rounded-xl border border-theme-border bg-theme-surface p-4 space-y-3">
            <form onSubmit={handleInactivitySearchSubmit} className="flex flex-col sm:flex-row gap-2">
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-theme-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  aria-label="Search user presence"
                  value={inactivitySearchInput}
                  onChange={(e) => setInactivitySearchInput(e.target.value)}
                  placeholder="Search user name or email..."
                  className="w-full rounded-lg border border-theme-border bg-theme-card pl-9 pr-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
                />
              </div>
              <Button type="submit" variant="primary" size="sm">
                Search
              </Button>
            </form>

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Filter inactivity scope"
                value={inactivityParams.inactive_only ? 'true' : 'false'}
                onChange={(e) =>
                  setInactivityParams((prev) => ({
                    ...prev,
                    inactive_only: e.target.value === 'true',
                    page: 1,
                  }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                <option value="true">
                  Inactive &gt; {inactivityParams.min_inactivity_days || 30} Days Only
                </option>
                <option value="false">All Users Presence</option>
              </select>

              <select
                aria-label="Minimum inactivity days"
                value={inactivityParams.min_inactivity_days || 30}
                onChange={(e) =>
                  setInactivityParams((prev) => ({
                    ...prev,
                    min_inactivity_days: Number(e.target.value),
                    page: 1,
                  }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                <option value={30}>Threshold: &gt; 30 days</option>
                <option value={60}>Threshold: &gt; 60 days</option>
                <option value={90}>Threshold: &gt; 90 days</option>
                <option value={180}>Threshold: &gt; 180 days</option>
              </select>

              <select
                aria-label="Filter inactivity by account type"
                value={inactivityParams.demo_mode || 'ALL'}
                onChange={(e) =>
                  setInactivityParams((prev) => ({
                    ...prev,
                    demo_mode: e.target.value as 'ALL' | 'GENUINE' | 'DEMO',
                    page: 1,
                  }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                <option value="ALL">Users: All</option>
                <option value="GENUINE">Users: Genuine</option>
                <option value="DEMO">Users: Demo</option>
              </select>

              <select
                aria-label="Sort user inactivity"
                value={inactivityParams.ordering || 'most_inactive'}
                onChange={(e) =>
                  setInactivityParams((prev) => ({ ...prev, ordering: e.target.value, page: 1 }))
                }
                className="rounded-lg border border-theme-border bg-theme-card px-3 py-1.5 text-xs text-theme-text"
              >
                <option value="most_inactive">Most Inactive First</option>
                <option value="least_inactive">Most Recently Active First</option>
                <option value="-last_seen_at">Last Seen (Newest)</option>
                <option value="-date_joined">Joined (Newest)</option>
                <option value="full_name">Name (A-Z)</option>
              </select>

              {(inactivityParams.search ||
                inactivityParams.demo_mode !== 'ALL' ||
                inactivityParams.min_inactivity_days !== 30 ||
                inactivityParams.inactive_only === false) && (
                <Button type="button" variant="ghost" size="sm" onClick={resetInactivityFilters}>
                  Reset
                </Button>
              )}
            </div>
          </div>

          {inactivityQuery.isLoading && <LoadingState message="Loading user presence & inactivity..." />}

          {inactivityQuery.isError && (
            <ErrorState
              title="Unable to Load Inactivity Report"
              message={
                inactivityQuery.error instanceof ApiClientError
                  ? inactivityQuery.error.message
                  : 'An error occurred while checking user inactivity.'
              }
              onRetry={() => inactivityQuery.refetch()}
            />
          )}

          {!inactivityQuery.isLoading &&
            !inactivityQuery.isError &&
            inactivityResults.length === 0 && (
              <EmptyState
                title={
                  inactivityParams.inactive_only
                    ? `No Users Inactive > ${thresholdDays} Days`
                    : 'No Users Matched'
                }
                description={
                  inactivityParams.inactive_only
                    ? `All evaluated accounts have recorded activity or login within the last ${thresholdDays} days.`
                    : 'No user accounts matched your current search or filters.'
                }
                icon={<UserCheck className="h-8 w-8 text-emerald-500" />}
              />
            )}

          {!inactivityQuery.isLoading &&
            !inactivityQuery.isError &&
            inactivityResults.length > 0 && (
              <div className="space-y-4">
                <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-surface">
                  <table className="min-w-full divide-y divide-theme-border text-sm">
                    <thead className="bg-theme-card/70 text-xs uppercase text-theme-text-muted">
                      <tr>
                        <th className="px-4 py-3 text-left font-semibold">User</th>
                        <th className="px-4 py-3 text-left font-semibold">Member Since</th>
                        <th className="px-4 py-3 text-left font-semibold">Last Presence</th>
                        <th className="px-4 py-3 text-left font-semibold">Portfolios Made</th>
                        <th className="px-4 py-3 text-left font-semibold">Inactivity Period</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-theme-border">
                      {inactivityResults.map((row) => (
                        <tr key={row.user.id} className="hover:bg-theme-card/40 transition-colors">
                          <td className="px-4 py-3 text-xs">
                            <Link
                              to={`/admin-panel/users/${row.user.id}`}
                              className="font-semibold text-theme-primary hover:underline"
                            >
                              {row.user.full_name || row.user.email}
                            </Link>
                            <div className="text-theme-text-muted">{row.user.email}</div>
                            <div className="mt-1 flex gap-1">
                              <span
                                className={`rounded-full px-1.5 py-0.5 text-[10px] font-medium ${
                                  row.user.is_active
                                    ? 'bg-emerald-500/10 text-emerald-500'
                                    : 'bg-rose-500/10 text-rose-500'
                                }`}
                              >
                                {row.user.is_active ? 'Active' : 'Suspended'}
                              </span>
                              {row.user.is_demo && (
                                <span className="rounded-full bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-500">
                                  Demo
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-xs">
                            <div className="font-medium text-theme-text">
                              {formatExactTimestamp(row.date_joined)}
                            </div>
                            <div className="text-theme-text-muted">{row.account_tenure_label}</div>
                          </td>
                          <td className="px-4 py-3 text-xs">
                            <div className="font-medium text-theme-text">
                              {formatExactTimestamp(row.last_seen_at)}
                            </div>
                            <div className="text-[11px] text-theme-text-muted">
                              Source: {row.activity_source.replace('_', ' ')}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-xs">
                            <div className="font-semibold text-theme-text">
                              {row.portfolio_count} portfolio{row.portfolio_count === 1 ? '' : 's'} ·{' '}
                              {row.investment_count} holding{row.investment_count === 1 ? '' : 's'}
                            </div>
                            {row.latest_portfolio_created_at && (
                              <div className="text-[11px] text-theme-text-muted">
                                Latest: {formatExactTimestamp(row.latest_portfolio_created_at)}
                              </div>
                            )}
                          </td>
                          <td className="px-4 py-3 text-xs">
                            {row.is_inactive_alert && row.inactivity_period_label ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-1 font-semibold text-amber-500">
                                <Clock className="h-3.5 w-3.5" />
                                {row.inactivity_period_label}
                              </span>
                            ) : (
                              <span className="text-theme-text-muted">
                                Within {row.inactivity_threshold_days}d window
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <AdminPaginationBar
                  currentPage={inactivityCurrentPage}
                  totalPages={inactivityTotalPages}
                  totalCount={inactivityTotalCount}
                  itemLabel="users"
                  hasPrevious={Boolean(inactivityQuery.data?.previous)}
                  hasNext={Boolean(inactivityQuery.data?.next)}
                  onPageChange={(nextPage) =>
                    setInactivityParams((prev) => ({ ...prev, page: nextPage }))
                  }
                />
              </div>
            )}
        </div>
      )}
    </div>
  );
};
