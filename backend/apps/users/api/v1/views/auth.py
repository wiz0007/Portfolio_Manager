import hashlib

from django.conf import settings
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError as DjangoValidationError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import exceptions as drf_exceptions
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.api.v1.serializers import (
    AccountDeletionRequestSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)
from apps.users.services.auth_service import AuthService
from apps.users.services.email_verification import EmailVerificationService
from apps.users.services.password_reset import PasswordResetService
from apps.users.services.rate_limit import (
    check_atomic_rate_limit,
    is_rate_limit_exceeded,
    reset_atomic_rate_limit,
)
from apps.users.services.user_service import UserService
from core.throttling import TrustedProxyScopedRateThrottle

LOGIN_FAILURE_MAX_ATTEMPTS = 10
LOGIN_FAILURE_WINDOW_SECONDS = 900


class CSRFTokenView(APIView):
    """
    Endpoint to initialize and return the CSRF cookie/token for state-changing API calls.
    """

    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    @extend_schema(
        summary="Initialize CSRF Token",
        description="Sets the CSRF cookie and returns the token for SPA state-changing requests.",
        responses={200: OpenApiResponse(description="CSRF cookie initialized")},
        tags=["Authentication"],
    )
    def get(self, request):
        token = get_token(request)
        return Response(
            {"detail": "CSRF cookie set", "csrfToken": token},
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name='dispatch')
class RegisterView(APIView):
    """
    Register a new user account with validated email, full name, and password.
    """

    permission_classes = [AllowAny]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="Register New User",
        description="Creates a new account, sends a verification email, and returns the created user profile.",
        request=RegisterSerializer,
        responses={
            201: OpenApiResponse(response=UserSerializer, description="User successfully registered"),
            400: OpenApiResponse(description="Validation error"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Send verification email asynchronously / via email backend
        EmailVerificationService.send_verification_email(user)

        # In production, registration does not create an authenticated session before verification.
        if not getattr(settings, 'REQUIRE_VERIFIED_EMAIL_FOR_API', False):
            AuthService.login_user(request, user)

        return Response(
            {
                "message": "User registered successfully.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_protect, name='dispatch')
class LoginView(APIView):
    """
    Authenticate user using email and password, establishing an HTTP-only session.
    """

    permission_classes = [AllowAny]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="User Login",
        description="Verifies credentials and establishes an authenticated session cookie.",
        request=LoginSerializer,
        responses={
            200: OpenApiResponse(response=UserSerializer, description="Login successful"),
            400: OpenApiResponse(description="Invalid credentials or inactive account"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        raw_email = request.data.get('email') if isinstance(request.data, dict) else None
        acct_key = None
        if isinstance(raw_email, str) and raw_email.strip():
            norm_email = raw_email.strip().lower()
            email_digest = hashlib.sha256(norm_email.encode('utf-8')).hexdigest()
            acct_key = f"auth_login_fail:{email_digest}"
            if is_rate_limit_exceeded(
                acct_key,
                max_requests=LOGIN_FAILURE_MAX_ATTEMPTS,
                window_seconds=LOGIN_FAILURE_WINDOW_SECONDS,
            ):
                return Response(
                    {
                        'detail': 'Too many failed login attempts. Please try again later.',
                        'code': 'account_rate_limited',
                    },
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

        serializer = LoginSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except drf_exceptions.ValidationError:
            if acct_key is not None:
                check_atomic_rate_limit(
                    acct_key,
                    max_requests=LOGIN_FAILURE_MAX_ATTEMPTS,
                    window_seconds=LOGIN_FAILURE_WINDOW_SECONDS,
                )
            raise

        user = serializer.validated_data['user']
        if acct_key is not None:
            reset_atomic_rate_limit(acct_key)

        if getattr(settings, 'REQUIRE_VERIFIED_EMAIL_FOR_API', False) and not user.is_email_verified:
            return Response(
                {'detail': 'Verify your email address before logging in.', 'code': 'email_not_verified'},
                status=status.HTTP_403_FORBIDDEN,
            )

        AuthService.login_user(request, user)

        return Response(
            {
                "message": "Login successful.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """
    Invalidate the current session and clear authentication cookies.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        summary="User Logout",
        description="Terminates the user session and flushes session cookies.",
        request=None,
        responses={200: OpenApiResponse(description="Successfully logged out")},
        tags=["Authentication"],
    )
    def post(self, request):
        AuthService.logout_user(request)
        return Response(
            {"message": "Logged out successfully."},
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name='dispatch')
class VerifyEmailView(APIView):
    """
    Validates a cryptographic email verification token and marks the account's email as verified.
    """

    permission_classes = [AllowAny]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="Verify Email Address",
        description="Validates a secure time-limited token and verifies the user's email address.",
        request=VerifyEmailSerializer,
        responses={
            200: OpenApiResponse(description="Email verified successfully or already verified"),
            400: OpenApiResponse(description="Invalid or expired token"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data['token']

        success, code, _user = EmailVerificationService.verify_token(token)
        if success:
            if code == 'already_verified':
                return Response(
                    {"message": "Email is already verified.", "status": "already_verified"},
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"message": "Email address verified successfully.", "status": "verified"},
                status=status.HTTP_200_OK,
            )

        if code == 'expired':
            return Response(
                {"detail": "Verification link has expired. Please request a new one.", "code": "expired"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"detail": "Invalid or tampered verification link.", "code": "invalid"},
            status=status.HTTP_400_BAD_REQUEST,
        )


@method_decorator(csrf_protect, name='dispatch')
class ResendVerificationView(APIView):
    """
    Requests a fresh verification email link for an unverified account.
    """

    permission_classes = [AllowAny]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="Resend Verification Email",
        description="Resends a time-limited verification email link with rate-limiting defense.",
        request=ResendVerificationSerializer,
        responses={
            200: OpenApiResponse(description="Generic confirmation response"),
            429: OpenApiResponse(description="Too many requests"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = ResendVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data.get('email')

        if not email and request.user and request.user.is_authenticated:
            email = request.user.email

        if not email:
            return Response(
                {"detail": "Email address is required to resend verification."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        allowed, code = EmailVerificationService.resend_verification_email(email)
        if not allowed and code == 'rate_limited':
            return Response(
                {"detail": "Too many verification requests. Please try again later.", "code": "rate_limited"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        return Response(
            {"message": "If an unverified account exists with this email, a verification link has been sent."},
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name='dispatch')
class PasswordResetRequestView(APIView):
    """
    Initiates a password reset flow for a registered email address without revealing account existence.
    """

    permission_classes = [AllowAny]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="Request Password Reset",
        description="Validates email format and sends password reset instructions if an eligible account exists.",
        request=PasswordResetRequestSerializer,
        responses={
            200: OpenApiResponse(description="Generic confirmation response"),
            400: OpenApiResponse(description="Invalid email format"),
            429: OpenApiResponse(description="Too many requests"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        allowed, code = PasswordResetService.request_password_reset(serializer.validated_data['email'])
        if not allowed and code == 'rate_limited':
            return Response(
                {"detail": "Too many password reset requests. Please try again later.", "code": "rate_limited"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        return Response(
            {"detail": "If an account exists with this email, password reset instructions have been sent."},
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name='dispatch')
class PasswordResetConfirmView(APIView):
    """
    Validates reset credentials, enforces the centralized password policy, updates the password,
    and invalidates active sessions.
    """

    permission_classes = [AllowAny]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="Confirm Password Reset",
        description="Validates UID and reset token, enforces password policy, updates password, and invalidates sessions.",
        request=PasswordResetConfirmSerializer,
        responses={
            200: OpenApiResponse(description="Password reset successful"),
            400: OpenApiResponse(description="Invalid/expired token or password validation failure"),
        },
        tags=["Authentication"],
    )
    def post(self, request):
        uid = request.data.get('uid', '')
        token = request.data.get('token', '')
        if isinstance(uid, str) and isinstance(token, str) and uid and token:
            reset_user = PasswordResetService.validate_reset_token(uid, token)
            if reset_user is None:
                return Response(
                    {
                        "detail": "Password reset link is invalid or has expired.",
                        "code": "invalid_or_expired_token",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            reset_user = None

        serializer = PasswordResetConfirmSerializer(data=request.data, context={'reset_user': reset_user})
        serializer.is_valid(raise_exception=True)

        try:
            PasswordResetService.confirm_password_reset_by_token(
                uid=serializer.validated_data['uid'],
                token=serializer.validated_data['token'],
                new_password=serializer.validated_data['new_password'],
                request=request,
            )
        except DjangoValidationError as exc:
            if getattr(exc, 'code', None) == 'invalid_or_expired_token':
                return Response(
                    {
                        "detail": "Password reset link is invalid or has expired.",
                        "code": "invalid_or_expired_token",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return Response(
                {"new_password": list(exc.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"detail": "Password has been reset successfully."},
            status=status.HTTP_200_OK,
        )


class CurrentUserView(APIView):
    """
    Retrieve or update current authenticated user profile.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Current User Profile",
        description="Returns the profile information of the currently authenticated user.",
        responses={
            200: UserSerializer,
            401: OpenApiResponse(description="Unauthenticated"),
        },
        tags=["Authentication", "User Profile"],
    )
    def get(self, request):
        from django.contrib.auth import get_user_model
        from django.db.models import Count, Q

        UserModel = get_user_model()
        annotated_user = (
            UserModel.objects.filter(pk=request.user.pk)
            .annotate(
                _portfolios_count=Count('portfolios', filter=Q(portfolios__is_archived=False), distinct=True),
                _active_investments_count=Count(
                    'investments',
                    filter=Q(investments__is_active=True, investments__is_visible=True),
                    distinct=True,
                ),
            )
            .first()
        )
        serializer = UserSerializer(annotated_user or request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update User Profile",
        description="Updates the profile information (full_name) for the currently authenticated user.",
        request=UserProfileUpdateSerializer,
        responses={
            200: UserSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Unauthenticated"),
        },
        tags=["User Profile"],
    )
    def patch(self, request):
        serializer = UserProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = UserService.update_profile(
            request.user,
            full_name=serializer.validated_data['full_name'],
            preferred_currency=serializer.validated_data.get('preferred_currency'),
            location=serializer.validated_data.get('location'),
            bio=serializer.validated_data.get('bio'),
        )
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class AccountDeletionRequestView(APIView):
    """Initiate a 24-hour cooldown before permanent account deactivation/deletion."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Request Account Deletion",
        description="Requires typing 'delete' and schedules account deletion with a 24-hour undo cooldown.",
        request=AccountDeletionRequestSerializer,
        responses={200: UserSerializer, 400: OpenApiResponse(description="Validation error")},
        tags=["User Account"],
    )
    def post(self, request):
        serializer = AccountDeletionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated_user = UserService.request_account_deletion(request.user)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else "Cannot schedule account deletion."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(UserSerializer(updated_user).data, status=status.HTTP_200_OK)


class AccountDeletionCancelView(APIView):
    """Undo a pending account deletion request within the 24-hour cooldown period."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Cancel Scheduled Deletion",
        description="Cancels a pending account deletion request before the 24-hour cooldown elapses.",
        responses={200: UserSerializer, 400: OpenApiResponse(description="Cooldown expired or none pending")},
        tags=["User Account"],
    )
    def post(self, request):
        try:
            updated_user = UserService.cancel_account_deletion(request.user)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else "Unable to cancel deletion."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(UserSerializer(updated_user).data, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    """Change authenticated user's password and invalidate prior sessions."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'auth'

    @extend_schema(
        summary="Change Password",
        description="Verifies current password, enforces centralized password policy, and rotates session version.",
        request=ChangePasswordSerializer,
        responses={200: OpenApiResponse(description="Password updated"), 400: OpenApiResponse(description="Validation error")},
        tags=["User Account"],
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated_user = UserService.change_password(
                request.user,
                current_password=serializer.validated_data['current_password'],
                new_password=serializer.validated_data['new_password'],
            )
        except DjangoValidationError as exc:
            if getattr(exc, 'message_dict', None):
                return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
            return Response({"new_password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        if hasattr(request, 'session'):
            update_session_auth_hash(request, updated_user)
        return Response({"detail": "Password updated successfully."}, status=status.HTTP_200_OK)


class RevokeOtherSessionsView(APIView):
    """Invalidate all other browser sessions for the authenticated user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Sign Out Other Devices",
        description="Increments session version to invalidate all other active sessions while keeping the current one.",
        responses={200: OpenApiResponse(description="Other sessions invalidated")},
        tags=["User Account"],
    )
    def post(self, request):
        updated_user = UserService.revoke_other_sessions(request.user)
        if hasattr(request, 'session'):
            update_session_auth_hash(request, updated_user)
        return Response(
            {"detail": "All other browser sessions have been signed out."},
            status=status.HTTP_200_OK,
        )
