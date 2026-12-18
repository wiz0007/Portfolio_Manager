import { apiClient } from '@/services/api/client';
import {
  User,
  RegisterRequest,
  LoginRequest,
  AuthResponse,
  PasswordResetRequestPayload,
  PasswordResetConfirmPayload,
  UpdateProfilePayload,
  ChangePasswordPayload,
} from '../types/auth';

export const authService = {
  async register(payload: RegisterRequest): Promise<AuthResponse> {
    return apiClient.post<AuthResponse>('/auth/register/', payload);
  },

  async login(payload: LoginRequest): Promise<AuthResponse> {
    return apiClient.post<AuthResponse>('/auth/login/', payload);
  },

  async logout(): Promise<{ message: string }> {
    return apiClient.post<{ message: string }>('/auth/logout/');
  },

  async getCurrentUser(): Promise<User> {
    return apiClient.get<User>('/auth/me/');
  },

  async updateProfile(payload: UpdateProfilePayload): Promise<User> {
    return apiClient.patch<User>('/users/me/', payload);
  },

  async requestAccountDeletion(confirmation: string): Promise<User> {
    return apiClient.post<User>('/users/me/delete-request/', { confirmation });
  },

  async cancelAccountDeletion(): Promise<User> {
    return apiClient.post<User>('/users/me/cancel-deletion/');
  },

  async changePassword(payload: ChangePasswordPayload): Promise<{ detail: string }> {
    return apiClient.post<{ detail: string }>('/users/me/change-password/', payload);
  },

  async revokeOtherSessions(): Promise<{ detail: string }> {
    return apiClient.post<{ detail: string }>('/users/me/revoke-sessions/');
  },

  async verifyEmail(payload: { token: string }): Promise<{ message: string; status: string }> {
    return apiClient.post<{ message: string; status: string }>('/auth/verify-email/', payload);
  },

  async resendVerification(payload?: { email?: string }): Promise<{ message: string }> {
    return apiClient.post<{ message: string }>('/auth/resend-verification/', payload || {});
  },

  async requestPasswordReset(payload: PasswordResetRequestPayload): Promise<{ detail: string }> {
    return apiClient.post<{ detail: string }>('/auth/password-reset/', payload);
  },

  async confirmPasswordReset(payload: PasswordResetConfirmPayload): Promise<{ detail: string }> {
    return apiClient.post<{ detail: string }>('/auth/password-reset/confirm/', payload);
  },
};

