import React, { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, Eye, EyeOff, Lock, TrendingUp } from 'lucide-react';

import { resetPasswordSchema, ResetPasswordFormData } from '../schemas/authSchemas';
import { useConfirmPasswordReset } from '../hooks/useAuth';
import { PasswordStrengthIndicator } from '../components/PasswordStrengthIndicator';
import { Button } from '@/shared/ui/Button';
import { getApiErrorData } from '@/services/api/client';
import { Input } from '@/shared/ui/Input';
import { Label } from '@/shared/ui/Label';
import { Card, CardHeader, CardTitle, CardDescription } from '@/shared/ui/Card';
import { Alert } from '@/shared/ui/Alert';
import { ThemeToggle } from '@/design-system';

function extractResetCredentialsFromHash(hash: string): { uid: string | null; token: string | null } {
  if (!hash) return { uid: null, token: null };
  const raw = hash.startsWith('#') ? hash.slice(1) : hash;
  if (!raw) return { uid: null, token: null };
  const params = new URLSearchParams(raw);
  const uid = params.get('uid');
  const token = params.get('token');
  return {
    uid: uid && uid.trim() ? uid : null,
    token: token && token.trim() ? token : null,
  };
}

export const ResetPasswordPage: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();

  // Keep reset credentials in memory only; never persist to browser storage.
  const [credentials] = useState(() => extractResetCredentialsFromHash(location.hash));
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [isTokenInvalid, setIsTokenInvalid] = useState(!credentials.uid || !credentials.token);
  const [isSuccess, setIsSuccess] = useState(false);

  const { mutate: confirmReset, isPending } = useConfirmPasswordReset();

  const {
    register,
    handleSubmit,
    watch,
    setError,
    formState: { errors },
  } = useForm<ResetPasswordFormData>({
    resolver: zodResolver(resetPasswordSchema),
    mode: 'onChange',
    defaultValues: {
      new_password: '',
      confirm_password: '',
    },
  });

  const newPasswordValue = watch('new_password') || '';

  useEffect(() => {
    // Immediately remove sensitive UID/token fragment from the visible browser URL.
    if (location.hash || location.search) {
      navigate(location.pathname, { replace: true });
    }
  }, [location.hash, location.search, location.pathname, navigate]);

  const onSubmit = (data: ResetPasswordFormData) => {
    if (!credentials.uid || !credentials.token) {
      setIsTokenInvalid(true);
      return;
    }

    setServerError(null);
    confirmReset(
      {
        uid: credentials.uid,
        token: credentials.token,
        new_password: data.new_password,
        confirm_password: data.confirm_password,
      },
      {
        onSuccess: () => {
          setIsSuccess(true);
        },
        onError: (err: unknown) => {
          const data = getApiErrorData<{
            code?: string;
            new_password?: string | string[];
            confirm_password?: string | string[];
          }>(err);
          const message = err instanceof Error ? err.message : undefined;
          if (data?.code === 'invalid_or_expired_token') {
            setIsTokenInvalid(true);
            setServerError(message || 'Password reset link is invalid or has expired.');
            return;
          }
          if (data && typeof data === 'object') {
            if (data.new_password) {
              const msg = Array.isArray(data.new_password)
                ? data.new_password.join(' ')
                : String(data.new_password);
              setError('new_password', { type: 'server', message: msg });
              setServerError(msg);
              return;
            }
            if (data.confirm_password) {
              const msg = Array.isArray(data.confirm_password)
                ? data.confirm_password.join(' ')
                : String(data.confirm_password);
              setError('confirm_password', { type: 'server', message: msg });
              return;
            }
          }
          setServerError(message || 'Unable to reset password. Please try again.');
        },
      }
    );
  };

  return (
    <div className="relative min-h-screen flex flex-col justify-center bg-theme-bg text-theme-text px-4 py-12 sm:px-6 lg:px-8 transition-colors duration-200">
      <div className="absolute top-0 right-4 sm:right-8 z-20">
        <ThemeToggle />
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="flex items-center justify-center gap-2.5 mb-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-theme-primary text-theme-text-inverse shadow-md">
            <TrendingUp className="h-6 w-6" />
          </div>
          <span className="text-2xl font-bold tracking-tight text-theme-text">
            Portfolio Manager
          </span>
        </div>
        <p className="text-center text-sm text-theme-text-muted">
          Create a strong new password for your account
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <Card className="border-theme-border bg-theme-card text-theme-text shadow-xl backdrop-blur-md">
          {isSuccess ? (
            <div className="text-center py-4 space-y-4">
              <CheckCircle2 className="h-12 w-12 text-emerald-500 mx-auto" />
              <div className="space-y-1.5">
                <CardTitle className="text-xl text-theme-text">Password Reset Successful</CardTitle>
                <CardDescription className="text-sm text-theme-text-muted">
                  Your password has been updated and any previous sessions have been signed out.
                  Please sign in with your new password.
                </CardDescription>
              </div>
              <Button
                type="button"
                variant="primary"
                fullWidth
                onClick={() => navigate('/login', { replace: true })}
              >
                Continue to Sign In
              </Button>
            </div>
          ) : isTokenInvalid ? (
            <div className="text-center py-4 space-y-4">
              <AlertCircle className="h-12 w-12 text-rose-500 mx-auto" />
              <div className="space-y-1.5">
                <CardTitle className="text-xl text-theme-text">Reset Link Invalid or Expired</CardTitle>
                <CardDescription className="text-sm text-theme-text-muted">
                  {serverError ||
                    'This password reset link is invalid, has expired, or has already been used.'}
                </CardDescription>
              </div>
              <div className="space-y-2.5 pt-2">
                <Button
                  type="button"
                  variant="primary"
                  fullWidth
                  onClick={() => navigate('/forgot-password')}
                >
                  Request a New Reset Link
                </Button>
                <Link
                  to="/login"
                  className="inline-flex items-center justify-center gap-1.5 text-sm font-medium text-theme-primary hover:underline pt-1"
                >
                  <ArrowLeft className="h-4 w-4" />
                  <span>Back to Sign In</span>
                </Link>
              </div>
            </div>
          ) : (
            <>
              <CardHeader>
                <CardTitle className="text-xl text-theme-text">Set a new password</CardTitle>
                <CardDescription className="text-theme-text-muted">
                  Choose a strong password that satisfies all security requirements.
                </CardDescription>
              </CardHeader>

              {serverError && (
                <div className="mb-6">
                  <Alert variant="error" title="Password Reset Error">
                    {serverError}
                  </Alert>
                </div>
              )}

              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
                <div>
                  <Label htmlFor="new_password" required className="text-theme-text-secondary">
                    New Password
                  </Label>
                  <div className="relative">
                    <Input
                      id="new_password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="new-password"
                      placeholder="Enter new password"
                      error={errors.new_password?.message}
                      {...register('new_password')}
                      className="bg-theme-surface border-theme-border text-theme-text placeholder:text-theme-text-muted pl-10 pr-10 focus:border-theme-primary"
                    />
                    <Lock className="absolute left-3 top-2.5 h-5 w-5 text-theme-text-muted pointer-events-none" />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-2.5 text-theme-text-muted hover:text-theme-text transition-colors"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
                    </button>
                  </div>
                  <PasswordStrengthIndicator password={newPasswordValue} />
                </div>

                <div>
                  <Label htmlFor="confirm_password" required className="text-theme-text-secondary">
                    Confirm New Password
                  </Label>
                  <div className="relative">
                    <Input
                      id="confirm_password"
                      type={showConfirmPassword ? 'text' : 'password'}
                      autoComplete="new-password"
                      placeholder="Repeat new password"
                      error={errors.confirm_password?.message}
                      {...register('confirm_password')}
                      className="bg-theme-surface border-theme-border text-theme-text placeholder:text-theme-text-muted pl-10 pr-10 focus:border-theme-primary"
                    />
                    <Lock className="absolute left-3 top-2.5 h-5 w-5 text-theme-text-muted pointer-events-none" />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                      className="absolute right-3 top-2.5 text-theme-text-muted hover:text-theme-text transition-colors"
                      aria-label={showConfirmPassword ? 'Hide password' : 'Show password'}
                    >
                      {showConfirmPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
                    </button>
                  </div>
                </div>

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  fullWidth
                  isLoading={isPending}
                  className="mt-2 font-semibold"
                >
                  Reset Password
                </Button>
              </form>

              <div className="mt-6 border-t border-theme-border pt-5 text-center text-sm text-theme-text-muted">
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1.5 font-medium text-theme-primary hover:underline transition-colors"
                >
                  <ArrowLeft className="h-4 w-4" />
                  <span>Back to Sign In</span>
                </Link>
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
};
