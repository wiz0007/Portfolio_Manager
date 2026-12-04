export const PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_LENGTH = 128;

export interface PasswordPolicyChecks {
  minLength: boolean;
  maxLength: boolean;
  hasUppercase: boolean;
  hasNumber: boolean;
  hasSpecial: boolean;
}

export type PasswordStrengthLevel = 'empty' | 'weak' | 'fair' | 'good' | 'strong';

export interface PasswordStrengthResult {
  checks: PasswordPolicyChecks;
  meetsPolicy: boolean;
  score: number;
  level: PasswordStrengthLevel;
  label: string;
}

export function evaluatePasswordPolicy(password: string): PasswordPolicyChecks {
  return {
    minLength: password.length >= PASSWORD_MIN_LENGTH,
    maxLength: password.length <= PASSWORD_MAX_LENGTH,
    hasUppercase: /[A-Z]/.test(password),
    hasNumber: /[0-9]/.test(password),
    hasSpecial: /[^A-Za-z0-9]/.test(password),
  };
}

export function evaluatePasswordStrength(password: string): PasswordStrengthResult {
  const checks = evaluatePasswordPolicy(password);
  const meetsPolicy =
    checks.minLength &&
    checks.maxLength &&
    checks.hasUppercase &&
    checks.hasNumber &&
    checks.hasSpecial;

  if (password.length === 0) {
    return {
      checks,
      meetsPolicy: false,
      score: 0,
      level: 'empty',
      label: '',
    };
  }

  // A password that fails any required backend policy rule cannot be reported as meeting policy or strong.
  if (!meetsPolicy) {
    return {
      checks,
      meetsPolicy: false,
      score: 1,
      level: 'weak',
      label: 'Weak — Incomplete Policy',
    };
  }

  const hasLowercase = /[a-z]/.test(password);
  const uniqueChars = new Set(password).size;

  if (password.length >= 14 && hasLowercase && uniqueChars >= 10) {
    return {
      checks,
      meetsPolicy: true,
      score: 4,
      level: 'strong',
      label: 'Strong',
    };
  }

  if (password.length >= 12 && (hasLowercase || uniqueChars >= 8)) {
    return {
      checks,
      meetsPolicy: true,
      score: 3,
      level: 'good',
      label: 'Good',
    };
  }

  return {
    checks,
    meetsPolicy: true,
    score: 2,
    level: 'fair',
    label: 'Fair — Meets Policy',
  };
}
