export interface User {
  id: string;
  email: string;
  full_name: string;
  preferred_currency?: string;
  location?: string;
  bio?: string;
  date_joined: string;
  last_login?: string | null;
  last_activity_at?: string | null;
  is_active?: boolean;
  is_email_verified?: boolean;
  email_verified_at?: string | null;
  deletion_requested_at?: string | null;
  deletion_scheduled_for?: string | null;
  portfolios_count?: number;
  active_investments_count?: number;
}

export interface UpdateProfilePayload {
  full_name: string;
  preferred_currency?: string;
  location?: string;
  bio?: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
  confirm_password: string;
}

export interface RegisterRequest {
  full_name: string;
  email: string;
  password: string;
  password_confirmation: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface AuthResponse {
  message: string;
  user: User;
}

export interface PasswordResetRequestPayload {
  email: string;
}

export interface PasswordResetConfirmPayload {
  uid: string;
  token: string;
  new_password: string;
  confirm_password: string;
}

export interface ApiErrorResponse {
  detail?: string | string[];
  email?: string[];
  password?: string[];
  password_confirmation?: string[];
  new_password?: string[];
  confirm_password?: string[];
  full_name?: string[];
  code?: string;
  [key: string]: unknown;
}

