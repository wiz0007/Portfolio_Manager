import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Shield,
  LogOut,
  Mail,
  CheckCircle2,
  AlertCircle,
  Send,
} from 'lucide-react';
import { useCurrentUser, useLogout, useResendVerification } from '@/features/authentication/hooks/useAuth';
import { Card, CardTitle } from '@/shared/ui/Card';
import { Button } from '@/shared/ui/Button';

export const AccountPage: React.FC = () => {
  const { data: user } = useCurrentUser();
  const { mutate: logout, isPending: isLoggingOut } = useLogout();
  const { mutate: resendVerification, isPending: isResending } = useResendVerification();
  const [resendStatus, setResendStatus] = useState<'idle' | 'success' | 'error'>('idle');
  const [resendMessage, setResendMessage] = useState<string>('');
  const navigate = useNavigate();

  const handleLogout = () => {
    logout(undefined, {
      onSuccess: () => {
        navigate('/login', { replace: true });
      },
    });
  };

  const handleResendVerification = () => {
    if (!user?.email) return;
    setResendStatus('idle');
    setResendMessage('');

    resendVerification(
      { email: user.email },
      {
        onSuccess: (data) => {
          setResendStatus('success');
          setResendMessage(data.message || 'Verification email has been sent. Check your inbox.');
        },
        onError: (err: unknown) => {
          setResendStatus('error');
          const message = err instanceof Error ? err.message : undefined;
          setResendMessage(message || 'Failed to send verification email. Please try again later.');
        },
      }
    );
  };

  const isActive = user?.is_active !== false;
  const isEmailVerified = Boolean(user?.is_email_verified);

  return (
    <div className="space-y-4 max-w-2xl">
      {/* Account Verification & Activation */}
      <Card className="border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] p-5 space-y-3">
        <CardTitle className="text-base text-[var(--color-text-primary)]">
          Account Status
        </CardTitle>

        {/* Registered Email & Verification */}
        <div className="p-3.5 rounded-lg bg-[var(--color-bg-subtle)] border border-[var(--color-border-subtle)] space-y-3">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 min-w-0">
              <Mail className="h-4 w-4 text-[var(--color-brand-primary)] shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <div className="text-[11px] font-semibold text-[var(--color-text-muted)] uppercase tracking-wider">
                  Registered Email
                </div>
                <div className="text-xs font-medium text-[var(--color-text-primary)] truncate">
                  {user?.email}
                </div>
              </div>
            </div>
            {isEmailVerified ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-400 border border-emerald-500/20 shrink-0">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Verified
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/10 px-2.5 py-0.5 text-xs font-medium text-amber-400 border border-amber-500/20 shrink-0">
                <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" /> Unverified
              </span>
            )}
          </div>

          {!isEmailVerified && (
            <div className="pt-2 border-t border-[var(--color-border-subtle)] flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-[var(--color-warning-text)]">
                Verify your email to keep full access.
              </span>
              <Button
                size="sm"
                variant="outline"
                onClick={handleResendVerification}
                disabled={isResending}
                leftIcon={<Send className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                {isResending ? 'Sending link...' : 'Resend Verification Link'}
              </Button>
            </div>
          )}

          {resendStatus === 'success' && (
            <div className="text-xs text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 rounded p-2">
              {resendMessage}
            </div>
          )}
          {resendStatus === 'error' && (
            <div className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 rounded p-2">
              {resendMessage}
            </div>
          )}
        </div>

        {/* Account Activation Status */}
        <div className="flex items-center justify-between p-3.5 rounded-lg bg-[var(--color-bg-subtle)] border border-[var(--color-border-subtle)]">
          <div className="flex items-center gap-2.5">
            <Shield className="h-4 w-4 text-[var(--color-brand-primary)]" aria-hidden="true" />
            <div>
              <div className="text-[11px] font-semibold text-[var(--color-text-muted)] uppercase tracking-wider">
                Account Activation
              </div>
              <div className="text-xs font-medium text-[var(--color-text-primary)]">
                {isActive ? 'Account Active' : 'Account Suspended'}
              </div>
            </div>
          </div>
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium border ${
              isActive
                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                : 'bg-rose-500/10 text-rose-400 border-rose-500/20'
            }`}
          >
            {isActive ? (
              <>
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Active
              </>
            ) : (
              <>
                <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" /> Inactive
              </>
            )}
          </span>
        </div>
      </Card>

      {/* Session Sign Out */}
      <Card className="border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-sm font-semibold text-[var(--color-text-primary)]">
              Sign Out
            </div>
            <div className="text-xs text-[var(--color-text-muted)]">
              End your current session on this browser.
            </div>
          </div>

          <Button
            variant="danger"
            size="sm"
            onClick={handleLogout}
            disabled={isLoggingOut}
            leftIcon={<LogOut className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {isLoggingOut ? 'Signing out...' : 'Sign Out'}
          </Button>
        </div>
      </Card>
    </div>
  );
};
