import React from 'react';
import { CheckCircle2, Lock, ShieldCheck } from 'lucide-react';
import { useAdminSession } from '../hooks/useAdminSession';

export const AdminDashboardPage: React.FC = () => {
  const { data: admin } = useAdminSession();

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-theme-border bg-theme-card p-6 shadow-sm">
        <div className="flex items-start gap-4">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-theme-primary-subtle text-theme-primary shrink-0">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div className="space-y-1">
            <h2 className="text-xl font-bold text-theme-text">
              Administrative Foundation Active
            </h2>
            <p className="text-sm text-theme-text-muted">
              Your session has been verified against the backend administrative authorization boundary.
            </p>
          </div>
        </div>

        {admin && (
          <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-4 pt-5 border-t border-theme-border text-sm">
            <div>
              <div className="text-xs text-theme-text-muted">Authenticated Administrator</div>
              <div className="font-medium text-theme-text mt-0.5">{admin.full_name}</div>
              <div className="text-xs text-theme-text-secondary">{admin.email}</div>
            </div>
            <div>
              <div className="text-xs text-theme-text-muted">Access Tier</div>
              <div className="font-medium text-theme-text mt-0.5">
                {admin.is_superuser ? 'Superuser' : 'Staff Administrator'}
              </div>
              <div className="text-xs text-theme-text-secondary">
                Group & permission management:{' '}
                {admin.permissions?.can_manage_groups_and_permissions ? 'Enabled' : 'Superuser only'}
              </div>
            </div>
            <div>
              <div className="text-xs text-theme-text-muted">Session Policy</div>
              <div className="flex items-center gap-1.5 font-medium text-emerald-500 mt-0.5">
                <CheckCircle2 className="h-4 w-4" />
                <span>Verified Active Session</span>
              </div>
              <div className="text-xs text-theme-text-secondary">
                CSRF-protected Django session auth
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-theme-border bg-theme-surface p-6">
        <div className="flex items-center gap-2 text-sm font-semibold text-theme-text">
          <Lock className="h-4 w-4 text-theme-primary" />
          <span>Sprint 1 Scope Notice</span>
        </div>
        <p className="mt-2 text-sm text-theme-text-muted leading-relaxed">
          This Sprint 1 landing view establishes authenticated admin routing, session verification,
          and audit infrastructure. Operational user management, portfolio inspection, financial
          modifications, and platform analytics will be enabled in subsequent sprints.
        </p>
      </div>
    </div>
  );
};
