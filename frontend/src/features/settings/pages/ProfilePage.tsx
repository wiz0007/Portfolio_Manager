import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  Activity,
  Briefcase,
  Calendar,
  Coins,
  FileText,
  Layers,
  Mail,
  MapPin,
  Pencil,
  Save,
  User as UserIcon,
  X,
} from 'lucide-react';
import { useCurrentUser, useUpdateProfile } from '@/features/authentication/hooks/useAuth';
import { Alert } from '@/shared/ui/Alert';
import { Button } from '@/shared/ui/Button';
import { Input } from '@/shared/ui/Input';
import { Label } from '@/shared/ui/Label';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from './SettingsPage.module.css';

const CURRENCY_OPTIONS = ['INR', 'USD', 'EUR', 'GBP', 'AUD', 'CAD', 'SGD', 'JPY', 'CHF', 'AED'] as const;

const profileSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, 'Full name must be at least 2 characters')
    .max(255, 'Full name cannot exceed 255 characters'),
  preferred_currency: z.enum(CURRENCY_OPTIONS),
  location: z.string().trim().max(120, 'Location cannot exceed 120 characters'),
  bio: z.string().trim().max(280, 'Bio cannot exceed 280 characters'),
});

type ProfileFormValues = z.infer<typeof profileSchema>;

const formatTimestamp = (iso?: string | null, fallback = 'Never'): string => {
  if (!iso) return fallback;
  try {
    return new Date(iso).toLocaleDateString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return fallback;
  }
};

export const ProfilePage: React.FC = () => {
  const { data: user } = useCurrentUser();
  const { mutate: updateProfile, isPending, error: mutationError } = useUpdateProfile();
  const [isEditing, setIsEditing] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const defaultCurrency = CURRENCY_OPTIONS.includes(
    (user?.preferred_currency || 'INR') as (typeof CURRENCY_OPTIONS)[number]
  )
    ? ((user?.preferred_currency || 'INR') as (typeof CURRENCY_OPTIONS)[number])
    : 'INR';

  const {
    register,
    handleSubmit,
    formState: { errors, isDirty },
    reset,
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    values: {
      full_name: user?.full_name || '',
      preferred_currency: defaultCurrency,
      location: user?.location || '',
      bio: user?.bio || '',
    },
  });

  const handleStartEdit = () => {
    setSuccessMessage(null);
    reset({
      full_name: user?.full_name || '',
      preferred_currency: defaultCurrency,
      location: user?.location || '',
      bio: user?.bio || '',
    });
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    reset({
      full_name: user?.full_name || '',
      preferred_currency: defaultCurrency,
      location: user?.location || '',
      bio: user?.bio || '',
    });
    setIsEditing(false);
  };

  const onSubmit = (values: ProfileFormValues) => {
    setSuccessMessage(null);
    updateProfile(
      {
        full_name: values.full_name,
        preferred_currency: values.preferred_currency,
        location: values.location || '',
        bio: values.bio || '',
      },
      {
        onSuccess: (updatedUser) => {
          setSuccessMessage('Profile updated successfully.');
          reset({
            full_name: updatedUser.full_name,
            preferred_currency:
              (updatedUser.preferred_currency as (typeof CURRENCY_OPTIONS)[number]) || 'INR',
            location: updatedUser.location || '',
            bio: updatedUser.bio || '',
          });
          setIsEditing(false);
        },
      }
    );
  };

  const initialLetter = (user?.full_name?.trim() || user?.email?.trim() || 'U')
    .charAt(0)
    .toUpperCase();

  return (
    <div className={styles.page}>
      {successMessage && (
        <Alert variant="success" title="Updated">
          {successMessage}
        </Alert>
      )}

      {mutationError && (
        <Alert variant="error" title="Update Failed">
          {mutationError.message || 'Unable to update profile. Please try again.'}
        </Alert>
      )}

      {/* Identity Header with Right-Aligned Edit Profile Trigger */}
      <div className={styles.identityBanner}>
        <div className={styles.identityLeft}>
          <div className={styles.avatarBadge} aria-hidden="true">
            {initialLetter}
          </div>
          <div className={styles.identityMeta}>
            <h2 className={styles.identityName}>{user?.full_name || 'Investor'}</h2>
            <div className={styles.identityEmail}>{user?.email}</div>
          </div>
        </div>

        {!isEditing && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleStartEdit}
            leftIcon={<Pencil className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Edit Profile
          </Button>
        )}
      </div>

      {/* Personal Details (Read Mode by default; Inline Form when Editing) */}
      <section className={sectionStyles.panel}>
        <div className={sectionStyles.panelHeader}>
          <div className={sectionStyles.panelHeadingGroup}>
            <h3 className={sectionStyles.panelTitle}>
              <UserIcon className={sectionStyles.panelTitleIcon} aria-hidden="true" />
              <span>Personal Details</span>
            </h3>
          </div>
        </div>

        {!isEditing ? (
          <div className={styles.fieldGrid}>
            <div className={styles.fieldTile}>
              <span className={styles.fieldLabel}>
                <UserIcon className={styles.fieldLabelIcon} aria-hidden="true" />
                Full Name
              </span>
              <span className={styles.fieldValue}>{user?.full_name || '—'}</span>
            </div>

            <div className={styles.fieldTile}>
              <span className={styles.fieldLabel}>
                <Mail className={styles.fieldLabelIcon} aria-hidden="true" />
                Email
              </span>
              <span className={styles.fieldValue}>{user?.email || '—'}</span>
            </div>

            <div className={styles.fieldTile}>
              <span className={styles.fieldLabel}>
                <Calendar className={styles.fieldLabelIcon} aria-hidden="true" />
                Member Since
              </span>
              <span className={styles.fieldValue}>
                {formatTimestamp(user?.date_joined, 'Recent')}
              </span>
            </div>

            <div className={styles.fieldTile}>
              <span className={styles.fieldLabel}>
                <Coins className={styles.fieldLabelIcon} aria-hidden="true" />
                Preferred Currency
              </span>
              <span className={styles.fieldValue}>{user?.preferred_currency || 'INR'}</span>
            </div>

            <div className={styles.fieldTile}>
              <span className={styles.fieldLabel}>
                <MapPin className={styles.fieldLabelIcon} aria-hidden="true" />
                Location
              </span>
              <span
                className={`${styles.fieldValue} ${!user?.location ? styles.fieldMuted : ''}`.trim()}
              >
                {user?.location || 'Not set'}
              </span>
            </div>

            <div className={`${styles.fieldTile} ${styles.fieldTileFull}`}>
              <span className={styles.fieldLabel}>
                <FileText className={styles.fieldLabelIcon} aria-hidden="true" />
                Investor Note / Bio
              </span>
              <span
                className={`${styles.fieldValue} ${!user?.bio ? styles.fieldMuted : ''}`.trim()}
              >
                {user?.bio || 'No bio added yet.'}
              </span>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className={styles.editForm}>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="full_name" className="text-[var(--color-text-secondary)]">
                  Full Name
                </Label>
                <Input
                  id="full_name"
                  type="text"
                  disabled={isPending}
                  placeholder="Enter your full name"
                  className="bg-[var(--color-bg-subtle)] border-[var(--color-border-subtle)] text-[var(--color-text-primary)]"
                  {...register('full_name')}
                />
                {errors.full_name && (
                  <p className="text-xs text-[var(--color-negative-text)]">{errors.full_name.message}</p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="preferred_currency" className="text-[var(--color-text-secondary)]">
                  Preferred Currency
                </Label>
                <select
                  id="preferred_currency"
                  disabled={isPending}
                  className={styles.selectInput}
                  {...register('preferred_currency')}
                >
                  {CURRENCY_OPTIONS.map((curr) => (
                    <option key={curr} value={curr}>
                      {curr}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="location" className="text-[var(--color-text-secondary)]">
                Location
              </Label>
              <Input
                id="location"
                type="text"
                disabled={isPending}
                placeholder="City, Country (e.g. Mumbai, India)"
                className="bg-[var(--color-bg-subtle)] border-[var(--color-border-subtle)] text-[var(--color-text-primary)]"
                {...register('location')}
              />
              {errors.location && (
                <p className="text-xs text-[var(--color-negative-text)]">{errors.location.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="bio" className="text-[var(--color-text-secondary)]">
                Investor Note / Bio
              </Label>
              <textarea
                id="bio"
                disabled={isPending}
                placeholder="Your investment horizon, goals, or strategy note..."
                className={styles.textAreaInput}
                {...register('bio')}
              />
              {errors.bio && (
                <p className="text-xs text-[var(--color-negative-text)]">{errors.bio.message}</p>
              )}
            </div>

            <div className={styles.formActions}>
              <Button
                type="submit"
                size="sm"
                disabled={isPending || !isDirty}
                leftIcon={<Save className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                {isPending ? 'Saving...' : 'Save Changes'}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={isPending}
                onClick={handleCancelEdit}
                leftIcon={<X className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                Cancel
              </Button>
            </div>
          </form>
        )}
      </section>

      {/* Portfolio Activity Snapshot */}
      <section className={sectionStyles.panel}>
        <div className={sectionStyles.panelHeader}>
          <div className={sectionStyles.panelHeadingGroup}>
            <h3 className={sectionStyles.panelTitle}>
              <Activity className={sectionStyles.panelTitleIcon} aria-hidden="true" />
              <span>Portfolio Activity Snapshot</span>
            </h3>
          </div>
        </div>

        <div className={styles.fieldGrid}>
          <div className={styles.fieldTile}>
            <span className={styles.fieldLabel}>
              <Briefcase className={styles.fieldLabelIcon} aria-hidden="true" />
              Portfolios Owned
            </span>
            <span className={styles.fieldValue}>{user?.portfolios_count ?? 0}</span>
          </div>

          <div className={styles.fieldTile}>
            <span className={styles.fieldLabel}>
              <Layers className={styles.fieldLabelIcon} aria-hidden="true" />
              Active Holdings
            </span>
            <span className={styles.fieldValue}>{user?.active_investments_count ?? 0}</span>
          </div>

          <div className={styles.fieldTile}>
            <span className={styles.fieldLabel}>
              <Activity className={styles.fieldLabelIcon} aria-hidden="true" />
              Last Active
            </span>
            <span className={styles.fieldValue}>
              {formatTimestamp(user?.last_activity_at || user?.last_login, 'Active now')}
            </span>
          </div>

          <div className={styles.fieldTile}>
            <span className={styles.fieldLabel}>
              <Mail className={styles.fieldLabelIcon} aria-hidden="true" />
              Email Verification
            </span>
            <span className={styles.fieldValue}>
              {user?.is_email_verified ? 'Verified' : 'Pending verification'}
            </span>
          </div>
        </div>
      </section>
    </div>
  );
};
