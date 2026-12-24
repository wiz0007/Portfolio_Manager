import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { authService } from '../services/authService';
import {
  ChangePasswordPayload,
  LoginRequest,
  PasswordResetConfirmPayload,
  PasswordResetRequestPayload,
  RegisterRequest,
  UpdateProfilePayload,
  User,
} from '../types/auth';
import { ApiClientError, resetCsrfCache } from '@/services/api/client';

export const AUTH_USER_QUERY_KEY = ['currentUser'];

export function useCurrentUser() {
  const queryClient = useQueryClient();

  return useQuery<User | null, ApiClientError>({
    queryKey: AUTH_USER_QUERY_KEY,
    queryFn: async () => {
      try {
        return await authService.getCurrentUser();
      } catch (err: unknown) {
        if (err instanceof ApiClientError && (err.status === 401 || err.status === 403)) {
          // If a previously authenticated session expired or was revoked, purge cached user data
          // while preserving public market-data caches.
          if (queryClient.getQueryData(AUTH_USER_QUERY_KEY)) {
            resetCsrfCache();
            queryClient.removeQueries({
              predicate: (q) =>
                q.queryKey[0] !== 'currentUser' && !String(q.queryKey[0]).startsWith('market'),
            });
          }
          return null;
        }
        throw err;
      }
    },
    retry: false,
    staleTime: 5 * 60 * 1000,
  });
}

export function useLogin() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (credentials: LoginRequest) => authService.login(credentials),
    onSuccess: (data) => {
      resetCsrfCache();
      queryClient.clear();
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, data.user);
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: RegisterRequest) => authService.register(payload),
    onSuccess: (data) => {
      resetCsrfCache();
      queryClient.clear();
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, data.user);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => authService.logout(),
    onSuccess: () => {
      resetCsrfCache();
      queryClient.clear();
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, null);
    },
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: UpdateProfilePayload) => authService.updateProfile(payload),
    onSuccess: (updatedUser) => {
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, updatedUser);
      queryClient.invalidateQueries({ queryKey: AUTH_USER_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: ['dashboardOverview'] });
    },
  });
}

export function useRequestAccountDeletion() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (confirmation: string) => authService.requestAccountDeletion(confirmation),
    onSuccess: (updatedUser) => {
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, updatedUser);
      queryClient.invalidateQueries({ queryKey: AUTH_USER_QUERY_KEY });
    },
  });
}

export function useCancelAccountDeletion() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => authService.cancelAccountDeletion(),
    onSuccess: (updatedUser) => {
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, updatedUser);
      queryClient.invalidateQueries({ queryKey: AUTH_USER_QUERY_KEY });
    },
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: (payload: ChangePasswordPayload) => authService.changePassword(payload),
    onSuccess: () => {
      resetCsrfCache();
    },
  });
}

export function useRevokeOtherSessions() {
  return useMutation({
    mutationFn: () => authService.revokeOtherSessions(),
    onSuccess: () => {
      resetCsrfCache();
    },
  });
}

export function useVerifyEmail() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: { token: string }) => authService.verifyEmail(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: AUTH_USER_QUERY_KEY });
    },
  });
}

export function useResendVerification() {
  return useMutation({
    mutationFn: (payload?: { email?: string }) => authService.resendVerification(payload),
  });
}

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: (payload: PasswordResetRequestPayload) => authService.requestPasswordReset(payload),
  });
}

export function useConfirmPasswordReset() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: PasswordResetConfirmPayload) => authService.confirmPasswordReset(payload),
    onSuccess: () => {
      resetCsrfCache();
      queryClient.clear();
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, null);
    },
  });
}

