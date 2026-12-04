import { describe, it, expect } from 'vitest';
import {
  registerSchema,
  loginSchema,
  forgotPasswordSchema,
  resetPasswordSchema,
} from './authSchemas';

describe('authSchemas', () => {
  describe('loginSchema', () => {
    it('should validate valid email and password', () => {
      const result = loginSchema.safeParse({
        email: 'user@example.com',
        password: 'Password123!',
      });
      expect(result.success).toBe(true);
    });

    it('should fail on invalid email format', () => {
      const result = loginSchema.safeParse({
        email: 'not-an-email',
        password: 'Password123!',
      });
      expect(result.success).toBe(false);
      if (!result.success) {
        expect(result.error.issues[0].message).toBe('Please enter a valid email address');
      }
    });

    it('should fail on empty password', () => {
      const result = loginSchema.safeParse({
        email: 'user@example.com',
        password: '',
      });
      expect(result.success).toBe(false);
      if (!result.success) {
        expect(result.error.issues[0].message).toBe('Password is required');
      }
    });
  });

  describe('registerSchema', () => {
    it('should validate matching passwords and valid fields', () => {
      const result = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'StrongPassword123!',
        password_confirmation: 'StrongPassword123!',
      });
      expect(result.success).toBe(true);
    });

    it('should fail when passwords do not match', () => {
      const result = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'StrongPassword123!',
        password_confirmation: 'DifferentPassword123!',
      });
      expect(result.success).toBe(false);
      if (!result.success) {
        expect(result.error.issues[0].message).toBe('Passwords do not match');
      }
    });

    it('should fail when password is shorter than 8 characters', () => {
      const result = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'short',
        password_confirmation: 'short',
      });
      expect(result.success).toBe(false);
      if (!result.success) {
        expect(result.error.issues[0].message).toBe('Password must be at least 8 characters');
      }
    });

    it('should enforce uppercase, digit, special character, and max 128 length without trimming spaces', () => {
      const noUpper = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'lowercase123!',
        password_confirmation: 'lowercase123!',
      });
      expect(noUpper.success).toBe(false);

      const noDigit = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'UppercaseOnly!',
        password_confirmation: 'UppercaseOnly!',
      });
      expect(noDigit.success).toBe(false);

      const noSpecial = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: 'Uppercase1234',
        password_confirmation: 'Uppercase1234',
      });
      expect(noSpecial.success).toBe(false);

      const tooLong = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: `${'A'.repeat(127)}1!`,
        password_confirmation: `${'A'.repeat(127)}1!`,
      });
      expect(tooLong.success).toBe(false);

      const withSpaces = registerSchema.safeParse({
        full_name: 'John Doe',
        email: 'john@example.com',
        password: ' ValidPass123! ',
        password_confirmation: ' ValidPass123! ',
      });
      expect(withSpaces.success).toBe(true);
      if (withSpaces.success) {
        expect(withSpaces.data.password).toBe(' ValidPass123! ');
      }
    });

    it('should fail when full_name is too short', () => {
      const result = registerSchema.safeParse({
        full_name: 'J',
        email: 'john@example.com',
        password: 'StrongPassword123!',
        password_confirmation: 'StrongPassword123!',
      });
      expect(result.success).toBe(false);
      if (!result.success) {
        expect(result.error.issues[0].message).toBe('Full name must be at least 2 characters');
      }
    });
  });

  describe('forgotPasswordSchema & resetPasswordSchema', () => {
    it('validates forgot password email format', () => {
      expect(forgotPasswordSchema.safeParse({ email: 'user@example.com' }).success).toBe(true);
      expect(forgotPasswordSchema.safeParse({ email: 'bad' }).success).toBe(false);
    });

    it('validates reset password policy and confirmation match', () => {
      expect(
        resetPasswordSchema.safeParse({
          new_password: 'NewPassword123!',
          confirm_password: 'NewPassword123!',
        }).success
      ).toBe(true);

      expect(
        resetPasswordSchema.safeParse({
          new_password: 'NewPassword123!',
          confirm_password: 'OtherPassword123!',
        }).success
      ).toBe(false);

      expect(
        resetPasswordSchema.safeParse({
          new_password: 'weakpassword',
          confirm_password: 'weakpassword',
        }).success
      ).toBe(false);
    });
  });
});

