import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { User, Mail, Calendar, Save } from 'lucide-react';
import { useCurrentUser, useUpdateProfile } from '@/features/authentication/hooks/useAuth';
import { Card, CardTitle, CardDescription } from '@/shared/ui/Card';
import { Button } from '@/shared/ui/Button';
import { Input } from '@/shared/ui/Input';
import { Label } from '@/shared/ui/Label';
import { Alert } from '@/shared/ui/Alert';

const profileSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, 'Full name must be at least 2 characters')
    .max(255, 'Full name cannot exceed 255 characters'),
});

type ProfileFormValues = z.infer<typeof profileSchema>;

export const ProfilePage: React.FC = () => {
  const { data: user } = useCurrentUser();
  const { mutate: updateProfile, isPending, error: mutationError } = useUpdateProfile();
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isDirty },
    reset,
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    values: {
      full_name: user?.full_name || '',
    },
  });

  const onSubmit = (values: ProfileFormValues) => {
    setSuccessMessage(null);
    updateProfile(values, {
      onSuccess: (updatedUser) => {
        setSuccessMessage('Profile name updated successfully.');
        reset({ full_name: updatedUser.full_name });
      },
    });
  };

  const formattedDate = user?.date_joined
    ? new Date(user.date_joined).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
    : 'Recent';

  return (
    <div className="space-y-4 max-w-2xl">
      {successMessage && (
        <Alert variant="success" title="Success">
          {successMessage}
        </Alert>
      )}

      {mutationError && (
        <Alert variant="error" title="Update Failed">
          {mutationError.message || 'Unable to update profile. Please try again.'}
        </Alert>
      )}

      {/* Editable Profile Information */}
      <Card className="border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] p-5">
        <CardTitle className="text-base text-[var(--color-text-primary)] mb-1">Personal Details</CardTitle>
        <CardDescription className="text-xs text-[var(--color-text-muted)] mb-4">
          Update the display name shown across your portfolios and header.
        </CardDescription>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="full_name" className="text-[var(--color-text-secondary)]">
              Full Name
            </Label>
            <div className="relative">
              <Input
                id="full_name"
                type="text"
                disabled={isPending}
                placeholder="Enter your full name"
                className="bg-[var(--color-bg-subtle)] border-[var(--color-border-subtle)] text-[var(--color-text-primary)] pl-10"
                {...register('full_name')}
              />
              <User className="absolute left-3 top-3 h-4 w-4 text-[var(--color-text-muted)] pointer-events-none" />
            </div>
            {errors.full_name && (
              <p className="text-xs text-[var(--color-negative-text)]">{errors.full_name.message}</p>
            )}
          </div>

          <div className="flex items-center gap-3 pt-1">
            <Button
              type="submit"
              size="sm"
              disabled={isPending || !isDirty}
              leftIcon={<Save className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {isPending ? 'Saving...' : 'Save Changes'}
            </Button>
            {isDirty && !isPending && (
              <span className="text-xs text-[var(--color-warning-text)]">Unsaved changes</span>
            )}
          </div>
        </form>
      </Card>

      {/* Account Identity Summary (no internal DB/UUID infra noise) */}
      <Card className="border-[var(--color-border-subtle)] bg-[var(--color-surface-card)] p-5">
        <CardTitle className="text-base text-[var(--color-text-primary)] mb-3">Account Identity</CardTitle>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="p-3.5 rounded-lg bg-[var(--color-bg-subtle)] border border-[var(--color-border-subtle)] space-y-1">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[var(--color-text-muted)] uppercase tracking-wider">
              <Mail className="h-3.5 w-3.5 text-[var(--color-brand-primary)]" aria-hidden="true" />
              <span>Registered Email</span>
            </div>
            <div className="text-xs font-medium text-[var(--color-text-primary)] break-all">{user?.email}</div>
          </div>

          <div className="p-3.5 rounded-lg bg-[var(--color-bg-subtle)] border border-[var(--color-border-subtle)] space-y-1">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[var(--color-text-muted)] uppercase tracking-wider">
              <Calendar className="h-3.5 w-3.5 text-[var(--color-brand-primary)]" aria-hidden="true" />
              <span>Member Since</span>
            </div>
            <div className="text-xs font-medium text-[var(--color-text-primary)]">{formattedDate}</div>
          </div>
        </div>
      </Card>
    </div>
  );
};
