import React from 'react';
import { Check, Circle } from 'lucide-react';
import {
  evaluatePasswordStrength,
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  PasswordStrengthLevel,
} from '../utils/passwordPolicy';

export interface PasswordStrengthIndicatorProps {
  password: string;
}

const BAR_COLORS: Record<PasswordStrengthLevel, string> = {
  empty: 'bg-theme-border',
  weak: 'bg-rose-500',
  fair: 'bg-amber-500',
  good: 'bg-cyan-500',
  strong: 'bg-emerald-500',
};

const LABEL_COLORS: Record<PasswordStrengthLevel, string> = {
  empty: 'text-theme-text-muted',
  weak: 'text-rose-400',
  fair: 'text-amber-400',
  good: 'text-cyan-400',
  strong: 'text-emerald-400',
};

export const PasswordStrengthIndicator: React.FC<PasswordStrengthIndicatorProps> = ({
  password,
}) => {
  const { checks, score, level, label } = evaluatePasswordStrength(password);

  const rules = [
    {
      id: 'length',
      label: `${PASSWORD_MIN_LENGTH}–${PASSWORD_MAX_LENGTH} characters`,
      met: checks.minLength && checks.maxLength,
    },
    {
      id: 'uppercase',
      label: 'At least one uppercase letter (A-Z)',
      met: checks.hasUppercase,
    },
    {
      id: 'number',
      label: 'At least one numeric digit (0-9)',
      met: checks.hasNumber,
    },
    {
      id: 'special',
      label: 'At least one special character',
      met: checks.hasSpecial,
    },
  ];

  return (
    <div className="mt-2.5 space-y-2 rounded-lg border border-theme-border/70 bg-theme-surface/60 p-3">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-theme-text-secondary">Password strength</span>
        <span
          role="status"
          aria-live="polite"
          data-testid="password-strength-label"
          className={`font-semibold ${LABEL_COLORS[level]}`}
        >
          {label || 'Enter a password'}
        </span>
      </div>

      <div className="grid grid-cols-4 gap-1.5" aria-hidden="true">
        {[1, 2, 3, 4].map((segment) => (
          <div
            key={segment}
            className={`h-1.5 rounded-full transition-colors duration-200 ${
              score >= segment ? BAR_COLORS[level] : 'bg-theme-border'
            }`}
          />
        ))}
      </div>

      <ul className="space-y-1 pt-0.5 text-[11px]">
        {rules.map((rule) => (
          <li
            key={rule.id}
            className={`flex items-center gap-1.5 transition-colors ${
              rule.met ? 'text-emerald-400' : 'text-theme-text-muted'
            }`}
          >
            {rule.met ? (
              <Check className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            ) : (
              <Circle className="h-3 w-3 shrink-0 opacity-60" aria-hidden="true" />
            )}
            <span>{rule.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
};
