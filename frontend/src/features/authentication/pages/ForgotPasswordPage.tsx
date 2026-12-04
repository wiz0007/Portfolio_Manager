import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router-dom';
import { ArrowLeft, Mail, TrendingUp } from 'lucide-react';

import { forgotPasswordSchema, ForgotPasswordFormData } from '../schemas/authSchemas';
import { useRequestPasswordReset } from '../hooks/useAuth';
import { Button } from '@/shared/ui/Button';
import { Input } from '@/shared/ui/Input';
import { Label } from '@/shared/ui/Label';
import { Card, CardHeader, CardTitle, CardDescription } from '@/shared/ui/Card';
import { Alert } from '@/shared/ui/Alert';
import { ThemeToggle } from '@/design-system';

export const ForgotPasswordPage: React.FC = () => {
  const [serverError, setServerError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const { mutate: requestReset, isPending } = useRequestPasswordReset();

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ForgotPasswordFormData>({
    resolver: zodResolver(forgotPasswordSchema),
    mode: 'onChange',
    defaultValues: {
      email: '',
    },
  });

  const onSubmit = (data: ForgotPasswordFormData) => {
    setServerError(null);
    setSuccessMessage(null);
    requestReset(data, {
      onSuccess: (res) => {
        setSuccessMessage(
          res.detail || 'If an account exists with this email, password reset instructions have been sent.'
        );
      },
      onError: (err: any) => {
        setServerError(err.message || 'Unable to process your request right now. Please try again later.');
      },
    });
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
          Account recovery &amp; credential security
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <Card className="border-theme-border bg-theme-card text-theme-text shadow-xl backdrop-blur-md">
          <CardHeader>
            <CardTitle className="text-xl text-theme-text">Forgot your password?</CardTitle>
            <CardDescription className="text-theme-text-muted">
              Enter your registered email address and we will send password reset instructions.
            </CardDescription>
          </CardHeader>

          {serverError && (
            <div className="mb-6">
              <Alert variant="error" title="Request Failed">
                {serverError}
              </Alert>
            </div>
          )}

          {successMessage && (
            <div className="mb-6">
              <Alert variant="success" title="Check your inbox">
                {successMessage}
              </Alert>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
            <div>
              <Label htmlFor="email" required className="text-theme-text-secondary">
                Email Address
              </Label>
              <div className="relative">
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="name@example.com"
                  error={errors.email?.message}
                  {...register('email')}
                  className="bg-theme-surface border-theme-border text-theme-text placeholder:text-theme-text-muted pl-10 focus:border-theme-primary"
                />
                <Mail className="absolute left-3 top-2.5 h-5 w-5 text-theme-text-muted pointer-events-none" />
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="md"
              fullWidth
              isLoading={isPending}
              className="font-semibold"
            >
              Send Reset Instructions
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
        </Card>
      </div>
    </div>
  );
};
