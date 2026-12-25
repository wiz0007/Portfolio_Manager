import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Shield, UserCheck, UserX } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { UserActivityDisplay } from '../components/UserActivityDisplay';
import { UserStatusBadge } from '../components/UserStatusBadge';
import { UserStatusConfirmation } from '../components/UserStatusConfirmation';
import { UserSummaryCards } from '../components/UserSummaryCards';
import { useAdminSession } from '../hooks/useAdminSession';
import {
  useAdminUserActivity,
  useAdminUserDetails,
  useUpdateAdminUserStatus,
} from '../hooks/useAdminUserDetails';
import { useAdminUserInvestments } from '../hooks/useAdminUserInvestments';
import { useAdminUserPortfolios } from '../hooks/useAdminUserPortfolios';
import { formatAccountDuration } from '../utils/formatAccountDuration';
import { formatCurrencyAmount, formatExactTimestamp, formatRelativeActivity } from '../utils/formatActivity';

type DetailTab = 'overview' | 'portfolios' | 'investments' | 'activity';

export const UserDetailsPage: React.FC = () => {
  const { userId = '' } = useParams<{ userId: string }>();
  const [activeTab, setActiveTab] = useState<DetailTab>('overview');
  const [showStatusModal, setShowStatusModal] = useState(false);
  const [statusFeedback, setStatusFeedback] = useState<string | null>(null);
  const [portfolioPage, setPortfolioPage] = useState(1);
  const [investmentPage, setInvestmentPage] = useState(1);

  useEffect(() => {
    setActiveTab('overview');
    setShowStatusModal(false);
    setStatusFeedback(null);
    setPortfolioPage(1);
    setInvestmentPage(1);
  }, [userId]);

  const { data: adminSession } = useAdminSession();
  const { data: user, isLoading, isError, error, refetch } = useAdminUserDetails(userId);
  const { data: portfoliosData, isLoading: loadingPortfolios } = useAdminUserPortfolios(
    userId,
    { page: portfolioPage },
    activeTab === 'portfolios'
  );
  const { data: investmentsData, isLoading: loadingInvestments } = useAdminUserInvestments(
    userId,
    { page: investmentPage },
    activeTab === 'investments'
  );
  const { data: activityData, isLoading: loadingActivity } = useAdminUserActivity(
    userId,
    activeTab === 'activity'
  );
  const {
    mutate: updateStatus,
    isPending: isUpdatingStatus,
    error: statusError,
    reset: resetStatusError,
  } = useUpdateAdminUserStatus(userId);

  if (isLoading) {
    return (
      <div data-testid="user-detail-loading" className="p-8 text-center text-sm text-theme-text-muted">
        Loading user profile...
      </div>
    );
  }

  if (isError || !user) {
    const isNotFound = error instanceof ApiClientError && (error.status === 404 || error.status === 400);
    return (
      <div
        data-testid="user-detail-error"
        className="rounded-xl border border-theme-border bg-theme-card p-8 text-center space-y-4"
      >
        <h2 className="text-lg font-bold text-theme-text">
          {isNotFound ? 'User Not Found' : 'Unable to Load User Profile'}
        </h2>
        <p className="text-sm text-theme-text-muted">
          {error instanceof ApiClientError
            ? error.message
            : 'An unexpected error occurred while fetching user information.'}
        </p>
        <div className="flex justify-center gap-3">
          {!isNotFound && (
            <Button type="button" variant="secondary" onClick={() => refetch()}>
              Retry
            </Button>
          )}
          <Link to="/admin-panel/users">
            <Button type="button" variant="primary">
              Back to Users
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const isSelf = adminSession?.id === user.id;
  const isTargetSuperuser = user.is_superuser;
  const canModifyTargetStatus = !isSelf && (!isTargetSuperuser || Boolean(adminSession?.is_superuser));

  const handleOpenStatusModal = () => {
    resetStatusError();
    setStatusFeedback(null);
    setShowStatusModal(true);
  };

  const handleConfirmStatus = (nextIsActive: boolean, reason: string) => {
    updateStatus(
      { is_active: nextIsActive, reason },
      {
        onSuccess: (resp) => {
          setShowStatusModal(false);
          setStatusFeedback(resp.message);
        },
      }
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/admin-panel/users"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-theme-text-muted hover:text-theme-text"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Users Directory</span>
        </Link>
      </div>

      {/* Profile Header */}
      <div className="rounded-xl border border-theme-border bg-theme-card p-6 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-2xl font-bold text-theme-text">{user.full_name}</h2>
              <UserStatusBadge isActive={user.is_active} />
              {user.is_superuser && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-amber-500/10 text-amber-500 border border-amber-500/20">
                  <Shield className="h-3 w-3" />
                  Superuser
                </span>
              )}
              {user.is_staff && !user.is_superuser && (
                <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-theme-primary-subtle text-theme-primary">
                  Staff
                </span>
              )}
              {user.is_demo && (
                <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-theme-surface border border-theme-border text-theme-text-secondary">
                  Demo Account
                </span>
              )}
            </div>
            <p className="text-sm text-theme-text-secondary">{user.email}</p>

            <div className="flex flex-wrap gap-6 pt-2 text-xs text-theme-text-muted">
              <div>
                <span className="block text-[11px] uppercase tracking-wider">Registered</span>
                <span className="text-theme-text font-medium">{formatExactTimestamp(user.date_joined)}</span>{' '}
                <span>({user.account_duration || formatAccountDuration(user.date_joined)})</span>
              </div>
              <div>
                <span className="block text-[11px] uppercase tracking-wider">Last Login</span>
                <span className="text-theme-text font-medium">
                  {user.last_login ? formatExactTimestamp(user.last_login) : 'Never logged in'}
                </span>
              </div>
              <div>
                <span className="block text-[11px] uppercase tracking-wider">Last Active</span>
                <UserActivityDisplay timestamp={user.last_activity_at} showExactInline />
              </div>
              <div>
                <span className="block text-[11px] uppercase tracking-wider">Email Verification</span>
                <span className="text-theme-text font-medium inline-flex items-center gap-1">
                  {user.is_email_verified ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                      Verified
                    </>
                  ) : (
                    'Unverified'
                  )}
                </span>
              </div>
            </div>
          </div>

          {/* Account Status Action Control */}
          <div className="flex flex-col items-start lg:items-end gap-2 shrink-0">
            {canModifyTargetStatus ? (
              <Button
                type="button"
                variant={user.is_active ? 'danger' : 'primary'}
                size="sm"
                onClick={handleOpenStatusModal}
              >
                {user.is_active ? (
                  <>
                    <UserX className="h-4 w-4 mr-1.5" />
                    Deactivate User
                  </>
                ) : (
                  <>
                    <UserCheck className="h-4 w-4 mr-1.5" />
                    Activate User
                  </>
                )}
              </Button>
            ) : (
              <div className="text-xs text-theme-text-muted px-3 py-1.5 rounded-lg bg-theme-surface border border-theme-border">
                {isSelf
                  ? 'Self-deactivation is disabled'
                  : 'Superuser privileges required to modify status'}
              </div>
            )}
          </div>
        </div>

        {statusFeedback && (
          <div className="mt-4 rounded-lg bg-emerald-500/10 border border-emerald-500/20 px-3 py-2 text-xs text-emerald-500">
            {statusFeedback}
          </div>
        )}
      </div>

      {/* Summary Cards */}
      <UserSummaryCards summary={user.portfolio_summary} />

      {/* Tabs */}
      <div className="border-b border-theme-border flex gap-6 overflow-x-auto" role="tablist">
        {(
          [
            { id: 'overview', label: 'Overview' },
            { id: 'portfolios', label: `Portfolios (${user.portfolio_summary.total_portfolios})` },
            { id: 'investments', label: `Investments (${user.portfolio_summary.total_investments})` },
            { id: 'activity', label: 'Activity' },
          ] as Array<{ id: DetailTab; label: string }>
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`pb-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
              activeTab === tab.id
                ? 'border-theme-primary text-theme-primary'
                : 'border-transparent text-theme-text-muted hover:text-theme-text'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Overview Tab */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl border border-theme-border bg-theme-card p-6 space-y-4">
            <h3 className="text-base font-semibold text-theme-text">Account Overview</h3>
            <dl className="grid grid-cols-2 gap-y-3 text-sm">
              <dt className="text-theme-text-muted">User ID</dt>
              <dd className="font-mono text-xs text-theme-text break-all">{user.id}</dd>
              <dt className="text-theme-text-muted">Account Duration</dt>
              <dd className="text-theme-text">{user.account_duration}</dd>
              <dt className="text-theme-text-muted">Last Login</dt>
              <dd className="text-theme-text">
                {user.last_login
                  ? formatRelativeActivity(user.last_login, { neverLabel: 'Never logged in', prefix: '' })
                  : 'Never logged in'}
              </dd>
              <dt className="text-theme-text-muted">Last Active</dt>
              <dd>
                <UserActivityDisplay timestamp={user.last_activity_at} />
              </dd>
            </dl>
          </div>

          <div className="rounded-xl border border-theme-border bg-theme-card p-6 space-y-4">
            <h3 className="text-base font-semibold text-theme-text">Asset Category Allocation</h3>
            {user.category_distribution.length === 0 ? (
              <p className="text-sm text-theme-text-muted">No valued active holdings recorded for this user.</p>
            ) : (
              <div className="space-y-3">
                {user.category_distribution.map((cat) => (
                  <div key={cat.category} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-medium text-theme-text">{cat.label}</span>
                      <span className="text-theme-text-secondary font-mono">
                        {formatCurrencyAmount(cat.market_value, user.portfolio_summary.reporting_currency)} ({cat.percentage}%)
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-theme-surface overflow-hidden">
                      <div
                        className="h-full bg-theme-primary rounded-full"
                        style={{ width: `${Math.min(Number(cat.percentage) || 0, 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Portfolios Tab */}
      {activeTab === 'portfolios' && (
        <div className="space-y-4">
          {loadingPortfolios ? (
            <div className="p-8 text-center text-sm text-theme-text-muted">Loading portfolios...</div>
          ) : !portfoliosData || portfoliosData.results.length === 0 ? (
            <div className="rounded-xl border border-theme-border bg-theme-card p-8 text-center text-sm text-theme-text-muted">
              This user has not created any portfolios yet.
            </div>
          ) : (
            <>
              <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-card">
                <table className="min-w-full divide-y divide-theme-border text-sm">
                  <thead className="bg-theme-surface/70 text-xs uppercase text-theme-text-muted">
                    <tr>
                      <th className="px-4 py-3 text-left">Portfolio Name</th>
                      <th className="px-4 py-3 text-left">Base Currency</th>
                      <th className="px-4 py-3 text-left">Created</th>
                      <th className="px-4 py-3 text-right">Asset Items</th>
                      <th className="px-4 py-3 text-right">Current Valuation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-theme-border">
                    {portfoliosData.results.map((p) => (
                      <tr key={p.id} className="hover:bg-theme-surface/40">
                        <td className="px-4 py-3 font-medium text-theme-text">
                          <Link to={`/admin-panel/portfolios/${p.id}`} className="text-theme-primary hover:underline">
                            {p.name}
                          </Link>
                          {p.description && <div className="text-xs text-theme-text-muted">{p.description}</div>}
                        </td>
                        <td className="px-4 py-3 text-theme-text-secondary">{p.base_currency}</td>
                        <td className="px-4 py-3 text-xs text-theme-text-secondary">
                          {new Date(p.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-theme-text">
                          {p.active_investment_count} / {p.total_investment_count}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-theme-text">
                          {formatCurrencyAmount(p.current_valuation, p.base_currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {(portfoliosData.previous || portfoliosData.next) && (
                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={!portfoliosData.previous}
                    onClick={() => setPortfolioPage((p) => Math.max(p - 1, 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={!portfoliosData.next}
                    onClick={() => setPortfolioPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Investments Tab */}
      {activeTab === 'investments' && (
        <div className="space-y-4">
          {loadingInvestments ? (
            <div className="p-8 text-center text-sm text-theme-text-muted">Loading investments...</div>
          ) : !investmentsData || investmentsData.results.length === 0 ? (
            <div className="rounded-xl border border-theme-border bg-theme-card p-8 text-center text-sm text-theme-text-muted">
              No investments found for this user.
            </div>
          ) : (
            <>
              <div className="overflow-x-auto rounded-xl border border-theme-border bg-theme-card">
                <table className="min-w-full divide-y divide-theme-border text-sm">
                  <thead className="bg-theme-surface/70 text-xs uppercase text-theme-text-muted">
                    <tr>
                      <th className="px-4 py-3 text-left">Asset Name</th>
                      <th className="px-4 py-3 text-left">Category</th>
                      <th className="px-4 py-3 text-left">Portfolio</th>
                      <th className="px-4 py-3 text-left">Acquired / Opened</th>
                      <th className="px-4 py-3 text-right">Initial Value</th>
                      <th className="px-4 py-3 text-right">Current Value</th>
                      <th className="px-4 py-3 text-left">State</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-theme-border">
                    {investmentsData.results.map((inv) => {
                      const det = (inv.asset_details || {}) as Record<string, unknown>;
                      const qtyDisplay = det.quantity ?? det.units ?? det.weight_grams ?? det.area;
                      return (
                      <tr key={inv.id} className="hover:bg-theme-surface/40">
                        <td className="px-4 py-3 font-medium text-theme-text">
                          <Link to={`/admin-panel/investments/${inv.id}`} className="text-theme-primary hover:underline">
                            {inv.display_name}
                          </Link>
                          <div className="text-xs text-theme-text-muted">
                            {inv.asset_type}
                            {qtyDisplay ? ` · Qty: ${String(qtyDisplay)}` : ''}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs text-theme-text-secondary capitalize">
                          {inv.category.replace('_', ' ')}
                        </td>
                        <td className="px-4 py-3 text-theme-text-secondary">
                          {inv.portfolio_id ? (
                            <Link to={`/admin-panel/portfolios/${inv.portfolio_id}`} className="hover:text-theme-primary hover:underline">
                              {inv.portfolio_name || '—'}
                            </Link>
                          ) : (
                            inv.portfolio_name || '—'
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-theme-text-secondary">
                          {inv.acquisition_date || '—'}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-theme-text-secondary">
                          {formatCurrencyAmount(inv.initial_value, inv.currency)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-theme-text">
                          {formatCurrencyAmount(inv.current_value, inv.currency)}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`text-xs font-medium ${
                              inv.is_active ? 'text-emerald-500' : 'text-theme-text-muted'
                            }`}
                          >
                            {inv.is_active ? 'Active' : 'Closed'}
                          </span>
                        </td>
                      </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {(investmentsData.previous || investmentsData.next) && (
                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={!investmentsData.previous}
                    onClick={() => setInvestmentPage((p) => Math.max(p - 1, 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={!investmentsData.next}
                    onClick={() => setInvestmentPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Activity Tab */}
      {activeTab === 'activity' && (
        <div className="space-y-4">
          {loadingActivity ? (
            <div className="p-8 text-center text-sm text-theme-text-muted">Loading activity history...</div>
          ) : (
            <>
              <div className="rounded-xl border border-theme-border bg-theme-card p-6">
                <h3 className="text-base font-semibold text-theme-text mb-4">Lifecycle & Session Activity</h3>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
                  <div>
                    <div className="text-xs text-theme-text-muted">Registration</div>
                    <div className="font-medium text-theme-text mt-1">{formatExactTimestamp(user.date_joined)}</div>
                  </div>
                  <div>
                    <div className="text-xs text-theme-text-muted">Last Login</div>
                    <div className="font-medium text-theme-text mt-1">
                      {user.last_login ? formatExactTimestamp(user.last_login) : 'Never logged in'}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-theme-text-muted">Last Meaningful Activity</div>
                    <div className="mt-1">
                      <UserActivityDisplay timestamp={activityData?.last_activity_at ?? user.last_activity_at} showExactInline />
                    </div>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-theme-border bg-theme-card p-6">
                <h3 className="text-base font-semibold text-theme-text mb-4">Administrative Status History</h3>
                {!activityData || activityData.admin_status_history.length === 0 ? (
                  <p className="text-sm text-theme-text-muted">No administrative status changes recorded.</p>
                ) : (
                  <div className="space-y-3">
                    {activityData.admin_status_history.map((entry) => (
                      <div
                        key={entry.id}
                        className="rounded-lg border border-theme-border bg-theme-surface/60 p-3 text-sm"
                      >
                        <div className="flex flex-wrap justify-between gap-2">
                          <span className="font-semibold text-theme-text">{entry.action}</span>
                          <span className="text-xs text-theme-text-muted">{formatExactTimestamp(entry.created_at)}</span>
                        </div>
                        <div className="text-xs text-theme-text-secondary mt-1">
                          Actor: {entry.actor_email || entry.actor_type}
                        </div>
                        {entry.reason && (
                          <div className="text-xs text-theme-text mt-1">Reason: {entry.reason}</div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {showStatusModal && (
        <UserStatusConfirmation
          userEmail={user.email}
          currentIsActive={user.is_active}
          isSubmitting={isUpdatingStatus}
          errorMessage={statusError ? statusError.message : null}
          onCancel={() => setShowStatusModal(false)}
          onConfirm={handleConfirmStatus}
        />
      )}
    </div>
  );
};
