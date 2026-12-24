import hashlib
import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.http import HttpRequest
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from apps.users.models import User
from apps.users.services.auth_service import AuthService
from apps.users.services.rate_limit import check_atomic_rate_limit
from apps.users.validators import validate_user_password

logger = logging.getLogger(__name__)

RESET_RATE_LIMIT_MAX_REQUESTS = 3
RESET_RATE_LIMIT_WINDOW_SECONDS = 3600  # 1 hour


class PasswordResetService:
    """
    Secure password reset token generation, delivery, validation, and session invalidation
    using Django's built-in PasswordResetTokenGenerator and session auth hash mechanism.
    """

    @staticmethod
    def _rate_limit_cache_key(normalized_email: str) -> str:
        email_digest = hashlib.sha256(normalized_email.encode('utf-8')).hexdigest()
        return f"pw_reset_req_{email_digest}"

    @classmethod
    def check_request_rate_limit(cls, email: str) -> bool:
        """
        Enforces a maximum of 3 password reset requests per email address per hour.
        Uses a SHA-256 key digest so raw emails, tokens, or passwords are not stored.
        """
        normalized_email = email.strip().lower()
        return check_atomic_rate_limit(
            cls._rate_limit_cache_key(normalized_email),
            max_requests=RESET_RATE_LIMIT_MAX_REQUESTS,
            window_seconds=RESET_RATE_LIMIT_WINDOW_SECONDS,
        )

    @staticmethod
    def encode_uid(user: User) -> str:
        return urlsafe_base64_encode(force_bytes(str(user.pk)))

    @staticmethod
    def decode_uid(uid: str) -> User | None:
        if not uid or not isinstance(uid, str):
            return None
        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            return User.objects.get(pk=user_id)
        except (TypeError, ValueError, OverflowError, ValidationError, User.DoesNotExist):
            return None

    @classmethod
    def generate_reset_credentials(cls, user: User) -> tuple[str, str]:
        uid = cls.encode_uid(user)
        token = default_token_generator.make_token(user)
        return uid, token

    @classmethod
    def send_reset_email(cls, user: User) -> bool:
        """
        Sends password reset email with uid & token in the URL fragment (/reset-password#uid=...&token=...).
        """
        uid, token = cls.generate_reset_credentials(user)
        base_url = getattr(settings, "FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/")
        reset_link = f"{base_url}/reset-password#uid={uid}&token={token}"
        timeout_minutes = max(1, getattr(settings, "PASSWORD_RESET_TIMEOUT", 1800) // 60)

        subject = "Reset your Portfolio Manager password"
        message = (
            f"Hello {user.full_name},\n\n"
            f"We received a request to reset the password for your Portfolio Manager account.\n\n"
            f"You can set a new password using the link below:\n"
            f"{reset_link}\n\n"
            f"This link will expire in {timeout_minutes} minutes.\n\n"
            f"If you did not request a password reset, please ignore this email; your password will remain unchanged."
        )

        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
            return True
        except Exception:
            logger.exception("Failed to send password reset email for user_id=%s", user.id)
            return False

    @classmethod
    def request_password_reset(cls, email: str) -> tuple[bool, str]:
        """
        Handles password reset requests with atomic rate limiting evaluated before
        account lookup so responses never reveal whether an email address exists.
        """
        normalized_email = email.strip().lower()
        if not cls.check_request_rate_limit(normalized_email):
            return False, "rate_limited"

        try:
            user = User.objects.filter(email__iexact=normalized_email).first()
        except Exception:
            user = None
        if user is None:
            return True, "sent"

        from apps.users.services.user_service import UserService
        if (
            getattr(user, 'is_demo', False)
            or not user.is_active
            or UserService.finalize_scheduled_deletion_if_due(user)
            or not user.has_usable_password()
        ):
            return True, "sent"

        cls.send_reset_email(user)
        return True, "sent"

    @classmethod
    def validate_reset_token(cls, uid: str, token: str) -> User | None:
        if not uid or not token or not isinstance(token, str):
            return None

        user = cls.decode_uid(uid)
        from apps.users.services.user_service import UserService
        if (
            user is None
            or getattr(user, 'is_demo', False)
            or not user.is_active
            or UserService.finalize_scheduled_deletion_if_due(user)
            or not user.has_usable_password()
        ):
            return None

        if not default_token_generator.check_token(user, token):
            return None

        return user

    @classmethod
    def confirm_password_reset_by_token(
        cls,
        *,
        uid: str,
        token: str,
        new_password: str,
        request: HttpRequest | None = None,
    ) -> User:
        """
        Atomically decode UID, acquire a row lock (`select_for_update`), revalidate
        active status and token against the current locked user record, enforce the
        centralized password policy, update the password hash, and commit so concurrent
        requests cannot reuse the same reset token.
        """
        if not uid or not isinstance(uid, str) or not token or not isinstance(token, str):
            raise ValidationError(
                {'detail': 'Password reset link is invalid or has expired.'},
                code='invalid_or_expired_token',
            )
        try:
            user_id = force_str(urlsafe_base64_decode(uid))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValidationError(
                {'detail': 'Password reset link is invalid or has expired.'},
                code='invalid_or_expired_token',
            ) from exc

        with transaction.atomic(using='default'):
            try:
                locked_user = User.objects.using('default').select_for_update().filter(pk=user_id).first()
            except (ValidationError, ValueError) as exc:
                raise ValidationError(
                    {'detail': 'Password reset link is invalid or has expired.'},
                    code='invalid_or_expired_token',
                ) from exc

            from apps.users.services.user_service import UserService
            if (
                locked_user is None
                or getattr(locked_user, 'is_demo', False)
                or not locked_user.is_active
                or UserService.finalize_scheduled_deletion_if_due(locked_user)
                or not locked_user.has_usable_password()
                or not default_token_generator.check_token(locked_user, token)
            ):
                raise ValidationError(
                    {'detail': 'Password reset link is invalid or has expired.'},
                    code='invalid_or_expired_token',
                )

            validate_user_password(new_password, user=locked_user)
            locked_user.set_password(new_password)
            locked_user.save(using='default', update_fields=['password', 'updated_at'])

        if request is not None and hasattr(request, 'session'):
            AuthService.logout_user(request)
        return locked_user

    @classmethod
    def confirm_password_reset(
        cls,
        user: User,
        new_password: str,
        request: HttpRequest | None = None,
    ) -> None:
        """
        Updates the user's password inside a row-locked transaction while enforcing
        the centralized password policy at the service boundary.
        """
        with transaction.atomic(using='default'):
            locked_user = User.objects.using('default').select_for_update().get(pk=user.pk)
            validate_user_password(new_password, user=locked_user)
            locked_user.set_password(new_password)
            locked_user.save(using='default', update_fields=['password', 'updated_at'])

        if request is not None and hasattr(request, 'session'):
            AuthService.logout_user(request)
