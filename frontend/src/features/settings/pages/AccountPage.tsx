import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock,
  KeyRound,
  LogOut,
  Mail,
  RotateCcw,
  Send,
  Shield,
  Smartphone,
  Trash2,
} from 'lucide-react';
import {
  useCancelAccountDeletion,
  useChangePassword,
  useCurrentUser,
  useLogout,
  useRequestAccountDeletion,
  useResendVerification,
  useRevokeOtherSessions,
} from '@/features/authentication/hooks/useAuth';
import { Dialog } from '@/design-system';
import { Alert } from '@/shared/ui/Alert';
import { Button } from '@/shared/ui/Button';
import { Input } from '@/shared/ui/Input';
import { Label } from '@/shared/ui/Label';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from './SettingsPage.module.css';

const formatDateTime = (iso?: string | null): string => {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleDateString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
};

const formatRemainingCooldown = (scheduledForIso?: string | null): string => {
  if (!scheduledForIso) return '';
  const diffMs = new Date(scheduledForIso).getTime() - Date.now();
  if (!Number.isFinite(diffMs) || diffMs <= 0) return 'Cooldown completing soon';
  const totalMinutes = Math.ceil(diffMs / (1000 * 60));
  const hours = Math.floor(totalMinutes / 60);
  const mins = totalMinutes % 60;
  return `${hours}h ${mins}m remaining to undo`;
};

export const AccountPage: React.FC = () => {
  const { data: user } = useCurrentUser();
  const { mutate: logout, isPending: isLoggingOut } = useLogout();
  const { mutate: resendVerification, isPending: isResending } = useResendVerification();
  const { mutate: requestDeletion, isPending: isRequestingDelete } = useRequestAccountDeletion();
  const { mutate: cancelDeletion, isPending: isCancellingDelete } = useCancelAccountDeletion();
  const { mutate: changePassword, isPending: isChangingPassword } = useChangePassword();
  const { mutate: revokeOtherSessions, isPending: isRevokingSessions } = useRevokeOtherSessions();

  const [resendStatus, setResendStatus] = useState<'idle' | 'success' | 'error'>('idle');
  const [resendMessage, setResendMessage] = useState<string>('');
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const [isPasswordOpen, setIsPasswordOpen] = useState(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [deleteConfirmation, setDeleteConfirmation] = useState('');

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

  const handlePasswordSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    changePassword(
      {
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      },
      {
        onSuccess: () => {
          setFeedback({ type: 'success', text: 'Password updated and prior sessions invalidated.' });
          setCurrentPassword('');
          setNewPassword('');
          setConfirmPassword('');
          setIsPasswordOpen(false);
        },
        onError: (err: unknown) => {
          const message = err instanceof Error ? err.message : 'Unable to update password.';
          setFeedback({ type: 'error', text: message });
        },
      }
    );
  };

  const handleRevokeOtherDevices = () => {
    setFeedback(null);
    revokeOtherSessions(undefined, {
      onSuccess: (res) => {
        setFeedback({ type: 'success', text: res.detail || 'Signed out of all other sessions.' });
      },
      onError: (err: unknown) => {
        const message = err instanceof Error ? err.message : 'Failed to revoke other sessions.';
        setFeedback({ type: 'error', text: message });
      },
    });
  };

  const handleConfirmAccountDeletion = () => {
    setFeedback(null);
    requestDeletion(deleteConfirmation, {
      onSuccess: () => {
        setIsDeleteModalOpen(false);
        setDeleteConfirmation('');
        setFeedback({
          type: 'success',
          text: 'Account deletion scheduled with a 24-hour cooldown window. You can undo any time before the timer ends.',
        });
      },
      onError: (err: unknown) => {
        const message = err instanceof Error ? err.message : 'Unable to schedule account deletion.';
        setFeedback({ type: 'error', text: message });
      },
    });
  };

  const handleUndoAccountDeletion = () => {
    setFeedback(null);
    cancelDeletion(undefined, {
      onSuccess: () => {
        setFeedback({ type: 'success', text: 'Scheduled account deletion cancelled.' });
      },
      onError: (err: unknown) => {
        const message = err instanceof Error ? err.message : 'Unable to cancel scheduled deletion.';
        setFeedback({ type: 'error', text: message });
      },
    });
  };

  const isActive = user?.is_active !== false;
  const isEmailVerified = Boolean(user?.is_email_verified);
  const scheduledDeletionAt = user?.deletion_scheduled_for;
  const isDeleteTextValid = deleteConfirmation.trim().toLowerCase() === 'delete';
  const remainingLabel = useMemo(
    () => formatRemainingCooldown(scheduledDeletionAt),
    [scheduledDeletionAt]
  );

  return (
    <div className={styles.page}>
      {feedback && (
        <Alert variant={feedback.type === 'success' ? 'success' : 'error'}>
          {feedback.text}
        </Alert>
      )}

      {/* Account Status & Verification */}
      <section className={sectionStyles.panel}>
        <div className={sectionStyles.panelHeader}>
          <div className={sectionStyles.panelHeadingGroup}>
            <h2 className={sectionStyles.panelTitle}>
              <Shield className={sectionStyles.panelTitleIcon} aria-hidden="true" />
              <span>Account Status</span>
            </h2>
          </div>
        </div>

        <div className={styles.settingRows}>
          <div className={styles.settingRow}>
            <div className={styles.settingRowLeft}>
              <Mail className="h-4 w-4 text-[var(--color-brand-primary)] shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <div className={styles.settingRowTitle}>Registered Email</div>
                <div className={styles.settingRowSub}>{user?.email}</div>
              </div>
            </div>
            {isEmailVerified ? (
              <span className={`${styles.statusPill} ${styles.statusPositive}`}>
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Verified
              </span>
            ) : (
              <div className="flex flex-wrap items-center gap-2">
                <span className={`${styles.statusPill} ${styles.statusWarning}`}>
                  <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" /> Unverified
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
          </div>

          {resendStatus === 'success' && (
            <Alert variant="success">{resendMessage}</Alert>
          )}
          {resendStatus === 'error' && (
            <Alert variant="error">{resendMessage}</Alert>
          )}

          <div className={styles.settingRow}>
            <div className={styles.settingRowLeft}>
              <Shield className="h-4 w-4 text-[var(--color-brand-primary)] shrink-0" aria-hidden="true" />
              <div>
                <div className={styles.settingRowTitle}>Account Activation</div>
                <div className={styles.settingRowSub}>
                  {isActive ? 'Account Active' : 'Account Suspended'}
                  {user?.last_login ? ` · Last sign-in ${formatDateTime(user.last_login)}` : ''}
                </div>
              </div>
            </div>
            <span
              className={`${styles.statusPill} ${
                isActive ? styles.statusPositive : styles.statusNegative
              }`.trim()}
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
        </div>
      </section>

      {/* Security & Session Management */}
      <section className={sectionStyles.panel}>
        <div className={sectionStyles.panelHeader}>
          <div className={sectionStyles.panelHeadingGroup}>
            <h2 className={sectionStyles.panelTitle}>
              <KeyRound className={sectionStyles.panelTitleIcon} aria-hidden="true" />
              <span>Security &amp; Sessions</span>
            </h2>
          </div>
        </div>

        <div className={styles.settingRows}>
          {/* Change Password Row */}
          <div className={styles.settingRow}>
            <div className={styles.settingRowLeft}>
              <KeyRound className="h-4 w-4 text-[var(--color-brand-primary)] shrink-0" aria-hidden="true" />
              <div>
                <div className={styles.settingRowTitle}>Password</div>
                <div className={styles.settingRowSub}>
                  Update your login password and rotate active security tokens.
                </div>
              </div>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setIsPasswordOpen((prev) => !prev)}
            >
              {isPasswordOpen ? 'Close' : 'Change Password'}
            </Button>
          </div>

          {isPasswordOpen && (
            <form onSubmit={handlePasswordSubmit} className={styles.editForm}>
              <div className="space-y-1.5">
                <Label htmlFor="current_password">Current Password</Label>
                <Input
                  id="current_password"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="new_password">New Password</Label>
                  <Input
                    id="new_password"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="confirm_password">Confirm New Password</Label>
                  <Input
                    id="confirm_password"
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                  />
                </div>
              </div>
              <div className={styles.formActions}>
                <Button type="submit" size="sm" disabled={isChangingPassword}>
                  {isChangingPassword ? 'Updating...' : 'Update Password'}
                </Button>
              </div>
            </form>
          )}

          {/* Revoke Other Sessions Row */}
          <div className={styles.settingRow}>
            <div className={styles.settingRowLeft}>
              <Smartphone className="h-4 w-4 text-[var(--color-brand-primary)] shrink-0" aria-hidden="true" />
              <div>
                <div className={styles.settingRowTitle}>Other Active Sessions</div>
                <div className={styles.settingRowSub}>
                  Sign out of any other browsers while staying signed in here.
                </div>
              </div>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={handleRevokeOtherDevices}
              disabled={isRevokingSessions}
            >
              {isRevokingSessions ? 'Revoking...' : 'Sign Out Other Devices'}
            </Button>
          </div>

          {/* Current Browser Sign Out */}
          <div className={styles.settingRow}>
            <div className={styles.settingRowLeft}>
              <LogOut className="h-4 w-4 text-[var(--color-text-muted)] shrink-0" aria-hidden="true" />
              <div>
                <div className={styles.settingRowTitle}>Sign Out</div>
                <div className={styles.settingRowSub}>End your current session on this browser.</div>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={handleLogout}
              disabled={isLoggingOut}
              leftIcon={<LogOut className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {isLoggingOut ? 'Signing Out...' : 'Sign Out'}
            </Button>
          </div>
        </div>
      </section>

      {/* Danger Zone: Scheduled Account Deletion with Typed "delete" & 24-Hour Undo Cooldown */}
      <section className={styles.dangerPanel} aria-label="Danger Zone">
        <div className={styles.dangerHeader}>
          <h2 className={styles.dangerTitle}>
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Danger Zone</span>
          </h2>
        </div>

        {scheduledDeletionAt ? (
          <div className={styles.cooldownBox}>
            <div className="space-y-1 min-w-0">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--color-negative-text)]">
                <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>Account Deletion Scheduled (24-Hour Cooldown Active)</span>
              </div>
              <div className="text-xs text-[var(--color-text-primary)]">
                Scheduled for deactivation on {formatDateTime(scheduledDeletionAt)} ({remainingLabel}).
              </div>
            </div>

            <Button
              size="sm"
              variant="outline"
              onClick={handleUndoAccountDeletion}
              disabled={isCancellingDelete}
              leftIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {isCancellingDelete ? 'Cancelling...' : 'Undo Deletion'}
            </Button>
          </div>
        ) : (
          <div className={styles.settingRows}>
            <div className={styles.settingRow}>
              <div className="min-w-0 flex-1">
                <div className={styles.settingRowTitle}>Delete Account</div>
                <div className={styles.settingRowSub}>
                  Schedule account deletion with a 24-hour cooldown window so you can undo before permanent deactivation.
                </div>
              </div>
              <Button
                variant="danger"
                size="sm"
                onClick={() => {
                  setDeleteConfirmation('');
                  setIsDeleteModalOpen(true);
                }}
                leftIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                Delete Account
              </Button>
            </div>
          </div>
        )}
      </section>

      {/* Typed "delete" Confirmation Modal */}
      <Dialog
        isOpen={isDeleteModalOpen}
        onClose={() => setIsDeleteModalOpen(false)}
        title="Confirm Account Deletion"
        description="Your account will enter a 24-hour cooldown period before deactivation. You can undo at any time within those 24 hours."
        maxWidth="sm"
      >
        <div className={styles.modalBody}>
          <p className={styles.modalNote}>
            To proceed, type <strong>delete</strong> in the box below:
          </p>
          <Input
            type="text"
            aria-label="Type delete to confirm"
            placeholder="delete"
            value={deleteConfirmation}
            onChange={(e) => setDeleteConfirmation(e.target.value)}
            disabled={isRequestingDelete}
          />
          <div className={styles.modalActions}>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setIsDeleteModalOpen(false)}
              disabled={isRequestingDelete}
            >
              Cancel
            </Button>
            <Button
              type="button"
              size="sm"
              variant="danger"
              disabled={!isDeleteTextValid || isRequestingDelete}
              onClick={handleConfirmAccountDeletion}
            >
              {isRequestingDelete ? 'Scheduling...' : 'Confirm Delete Account'}
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
};
