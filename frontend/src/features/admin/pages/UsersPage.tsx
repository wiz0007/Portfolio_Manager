import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw, Search, Users as UsersIcon } from 'lucide-react';
import { ApiClientError } from '@/services/api/client';
import { Button } from '@/shared/ui/Button';
import { UserTable } from '../components/UserTable';
import { useAdminUsers } from '../hooks/useAdminUsers';
import { AdminUsersQueryParams } from '../types/adminUser';

type AdvancedFilterKey =
  | 'joined_after'
  | 'joined_before'
  | 'active_after'
  | 'active_before'
  | 'min_portfolios'
  | 'max_portfolios'
  | 'min_investments'
  | 'max_investments';

const EMPTY_ADVANCED_FILTERS: Record<AdvancedFilterKey, string> = {
  joined_after: '',
  joined_before: '',
  active_after: '',
  active_before: '',
  min_portfolios: '',
  max_portfolios: '',
  min_investments: '',
  max_investments: '',
};

function validateAdvancedFilters(draft: Record<AdvancedFilterKey, string>): string | null {
  if (draft.joined_after && draft.joined_before && draft.joined_after > draft.joined_before) {
    return 'Joined From date cannot be later than Joined To date.';
  }
  if (draft.active_after && draft.active_before && draft.active_after > draft.active_before) {
    return 'Active From date cannot be later than Active To date.';
  }
  const intFields: Array<[AdvancedFilterKey, string]> = [
    ['min_portfolios', 'Min portfolios'],
    ['max_portfolios', 'Max portfolios'],
    ['min_investments', 'Min investments'],
    ['max_investments', 'Max investments'],
  ];
  for (const [key, label] of intFields) {
    const raw = draft[key].trim();
    if (!raw) continue;
    if (!/^\d+$/.test(raw)) {
      return `${label} must be a non-negative integer.`;
    }
  }
  if (
    draft.min_portfolios.trim() &&
    draft.max_portfolios.trim() &&
    Number(draft.min_portfolios) > Number(draft.max_portfolios)
  ) {
    return 'Min portfolios cannot exceed max portfolios.';
  }
  if (
    draft.min_investments.trim() &&
    draft.max_investments.trim() &&
    Number(draft.min_investments) > Number(draft.max_investments)
  ) {
    return 'Min investments cannot exceed max investments.';
  }
  return null;
}

export const UsersPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchInput, setSearchInput] = useState('');
  const [advancedDraft, setAdvancedDraft] = useState<Record<AdvancedFilterKey, string>>(EMPTY_ADVANCED_FILTERS);
  const [filterValidationError, setFilterValidationError] = useState<string | null>(null);
  const [params, setParams] = useState<AdminUsersQueryParams>({
    page: 1,
    page_size: 20,
    search: '',
    is_active: '',
    is_verified: '',
    is_demo: '',
    ordering: '-date_joined',
  });

  const { data, isLoading, isError, error, refetch, isFetching } = useAdminUsers(params);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setParams((prev) => ({ ...prev, search: searchInput.trim(), page: 1 }));
  };

  const handleFilterChange = (key: 'is_active' | 'is_verified' | 'is_demo', value: '' | 'true' | 'false') => {
    setParams((prev) => ({ ...prev, [key]: value, page: 1 }));
  };

  const handleAdvancedFilterChange = (key: AdvancedFilterKey, value: string) => {
    const nextDraft = { ...advancedDraft, [key]: value };
    setAdvancedDraft(nextDraft);
    const validationErr = validateAdvancedFilters(nextDraft);
    setFilterValidationError(validationErr);
    if (!validationErr) {
      setParams((prev) => ({
        ...prev,
        joined_after: nextDraft.joined_after || undefined,
        joined_before: nextDraft.joined_before || undefined,
        active_after: nextDraft.active_after || undefined,
        active_before: nextDraft.active_before || undefined,
        min_portfolios: nextDraft.min_portfolios.trim() || undefined,
        max_portfolios: nextDraft.max_portfolios.trim() || undefined,
        min_investments: nextDraft.min_investments.trim() || undefined,
        max_investments: nextDraft.max_investments.trim() || undefined,
        page: 1,
      }));
    }
  };

  const handleSortChange = (field: string) => {
    setParams((prev) => {
      const nextOrdering = prev.ordering === `-${field}` ? field : `-${field}`;
      return { ...prev, ordering: nextOrdering, page: 1 };
    });
  };

  const handleResetFilters = () => {
    setSearchInput('');
    setAdvancedDraft(EMPTY_ADVANCED_FILTERS);
    setFilterValidationError(null);
    setParams({
      page: 1,
      page_size: 20,
      search: '',
      is_active: '',
      is_verified: '',
      is_demo: '',
      ordering: '-date_joined',
    });
  };

  const users = data?.results || [];
  const totalCount = data?.count || 0;
  const currentPage = params.page || 1;
  const pageSize = params.page_size || 20;
  const totalPages = Math.max(Math.ceil(totalCount / pageSize), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-theme-text">User Management</h2>
          <p className="text-sm text-theme-text-muted">
            Inspect registered users, activity timestamps, portfolio aggregates, and account status.
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => refetch()}
          disabled={isFetching}
        >
          <RefreshCw className={`h-4 w-4 mr-1.5 ${isFetching ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {/* Search and Server-Side Filters */}
      <div className="rounded-xl border border-theme-border bg-theme-surface p-4 space-y-3">
        <div className="flex flex-col lg:flex-row gap-3">
          <form onSubmit={handleSearchSubmit} className="flex-1 flex gap-2">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-theme-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                aria-label="Search users by name or email"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search by full name or email..."
                className="w-full rounded-lg border border-theme-border bg-theme-card pl-9 pr-3 py-2 text-sm text-theme-text focus:outline-none focus:ring-2 focus:ring-theme-primary"
              />
            </div>
            <Button type="submit" variant="primary" size="sm">
              Search
            </Button>
          </form>

          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Filter by account status"
              value={params.is_active || ''}
              onChange={(e) => handleFilterChange('is_active', e.target.value as '' | 'true' | 'false')}
              className="rounded-lg border border-theme-border bg-theme-card px-3 py-2 text-sm text-theme-text"
            >
              <option value="">All Statuses</option>
              <option value="true">Active Only</option>
              <option value="false">Inactive Only</option>
            </select>

            <select
              aria-label="Filter by email verification"
              value={params.is_verified || ''}
              onChange={(e) => handleFilterChange('is_verified', e.target.value as '' | 'true' | 'false')}
              className="rounded-lg border border-theme-border bg-theme-card px-3 py-2 text-sm text-theme-text"
            >
              <option value="">All Verification</option>
              <option value="true">Verified Only</option>
              <option value="false">Unverified Only</option>
            </select>

            <select
              aria-label="Filter by account classification"
              value={params.is_demo || ''}
              onChange={(e) => handleFilterChange('is_demo', e.target.value as '' | 'true' | 'false')}
              className="rounded-lg border border-theme-border bg-theme-card px-3 py-2 text-sm text-theme-text"
            >
              <option value="">Genuine & Demo</option>
              <option value="false">Genuine Users Only</option>
              <option value="true">Demo Users Only</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-2 border-t border-theme-border/60">
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-joined-after" className="text-xs font-medium text-theme-text-muted">
              Joined From
            </label>
            <input
              id="filter-joined-after"
              type="date"
              aria-label="Joined after date"
              value={advancedDraft.joined_after}
              onChange={(e) => handleAdvancedFilterChange('joined_after', e.target.value)}
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-joined-before" className="text-xs font-medium text-theme-text-muted">
              Joined To
            </label>
            <input
              id="filter-joined-before"
              type="date"
              aria-label="Joined before date"
              value={advancedDraft.joined_before}
              onChange={(e) => handleAdvancedFilterChange('joined_before', e.target.value)}
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-active-after" className="text-xs font-medium text-theme-text-muted">
              Active From
            </label>
            <input
              id="filter-active-after"
              type="date"
              aria-label="Active after date"
              value={advancedDraft.active_after}
              onChange={(e) => handleAdvancedFilterChange('active_after', e.target.value)}
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-active-before" className="text-xs font-medium text-theme-text-muted">
              Active To
            </label>
            <input
              id="filter-active-before"
              type="date"
              aria-label="Active before date"
              value={advancedDraft.active_before}
              onChange={(e) => handleAdvancedFilterChange('active_before', e.target.value)}
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-min-portfolios" className="text-xs font-medium text-theme-text-muted">
              Min Portfolios
            </label>
            <input
              id="filter-min-portfolios"
              type="number"
              min={0}
              aria-label="Minimum portfolios"
              value={advancedDraft.min_portfolios}
              onChange={(e) => handleAdvancedFilterChange('min_portfolios', e.target.value)}
              placeholder="0"
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-max-portfolios" className="text-xs font-medium text-theme-text-muted">
              Max Portfolios
            </label>
            <input
              id="filter-max-portfolios"
              type="number"
              min={0}
              aria-label="Maximum portfolios"
              value={advancedDraft.max_portfolios}
              onChange={(e) => handleAdvancedFilterChange('max_portfolios', e.target.value)}
              placeholder="Any"
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-min-investments" className="text-xs font-medium text-theme-text-muted">
              Min Investments
            </label>
            <input
              id="filter-min-investments"
              type="number"
              min={0}
              aria-label="Minimum investments"
              value={advancedDraft.min_investments}
              onChange={(e) => handleAdvancedFilterChange('min_investments', e.target.value)}
              placeholder="0"
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="filter-max-investments" className="text-xs font-medium text-theme-text-muted">
              Max Investments
            </label>
            <input
              id="filter-max-investments"
              type="number"
              min={0}
              aria-label="Maximum investments"
              value={advancedDraft.max_investments}
              onChange={(e) => handleAdvancedFilterChange('max_investments', e.target.value)}
              placeholder="Any"
              className="rounded-lg border border-theme-border bg-theme-card px-2.5 py-1.5 text-xs text-theme-text"
            />
          </div>
        </div>
        {filterValidationError && (
          <p role="alert" className="text-xs text-rose-500 font-medium">
            {filterValidationError}
          </p>
        )}
      </div>

      {/* Loading State */}
      {isLoading && (
        <div
          data-testid="admin-users-loading"
          className="rounded-xl border border-theme-border bg-theme-card p-12 text-center text-sm text-theme-text-muted"
        >
          Loading users directory...
        </div>
      )}

      {/* Error State */}
      {!isLoading && isError && (
        <div
          data-testid="admin-users-error"
          className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-8 text-center space-y-3"
        >
          <p className="text-sm font-medium text-rose-500">
            {error instanceof ApiClientError
              ? error.message
              : 'Unable to load user directory. Please check your connection and try again.'}
          </p>
          <Button type="button" variant="secondary" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && !isError && users.length === 0 && (
        <div
          data-testid="admin-users-empty"
          className="rounded-xl border border-theme-border bg-theme-card p-12 text-center space-y-3"
        >
          <UsersIcon className="h-8 w-8 text-theme-text-muted mx-auto" />
          <div className="text-base font-semibold text-theme-text">No matching users found</div>
          <p className="text-sm text-theme-text-muted">
            Try adjusting your search term or active filter selection.
          </p>
          <Button type="button" variant="secondary" size="sm" onClick={handleResetFilters}>
            Reset Filters
          </Button>
        </div>
      )}

      {/* Users Table + Pagination */}
      {!isLoading && !isError && users.length > 0 && (
        <>
          <UserTable
            users={users}
            ordering={params.ordering || '-date_joined'}
            onSortChange={handleSortChange}
            onSelectUser={(userId) => navigate(`/admin-panel/users/${userId}`)}
          />

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs text-theme-text-secondary">
            <div>
              Showing page <span className="font-semibold text-theme-text">{currentPage}</span> of{' '}
              <span className="font-semibold text-theme-text">{totalPages}</span> ({totalCount} total users)
            </div>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!data?.previous || currentPage <= 1}
                onClick={() => setParams((p) => ({ ...p, page: Math.max((p.page || 1) - 1, 1) }))}
              >
                Previous
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!data?.next}
                onClick={() => setParams((p) => ({ ...p, page: (p.page || 1) + 1 }))}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
