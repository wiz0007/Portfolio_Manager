"""Dual-source administrator authorization service (ENV + DB allowlists)."""
import logging
from typing import Any, FrozenSet, Iterable, Optional, Tuple

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import DatabaseError, connections
from django.utils import timezone

from apps.admin_panel.models import AdminEmailAllowlist

logger = logging.getLogger(__name__)

GENERIC_ADMIN_DENIAL_MESSAGE = 'Administrator access is not permitted.'


class AdminAuthorizationService:
    """
    Centralized dual-source authorization policy for all administrative APIs,
    Django Admin, and privileged admin services.
    """

    @staticmethod
    def normalize_email(email: Optional[str]) -> str:
        if not email or not isinstance(email, str):
            return ''
        cleaned = email.strip()
        if '@' not in cleaned:
            return ''
        local, domain = cleaned.rsplit('@', 1)
        return f"{local.strip()}@{domain.strip().lower()}".lower()

    @classmethod
    def parse_allowed_emails(cls, raw_value: Any) -> FrozenSet[str]:
        """
        Safely parse comma-separated string or iterable of admin emails.
        Rejects wildcards, domain-only patterns, and malformed emails. Fails closed.
        Never logs raw email lists.
        """
        if not raw_value:
            return frozenset()

        if isinstance(raw_value, str):
            candidates: Iterable[Any] = raw_value.split(',')
        elif isinstance(raw_value, (list, tuple, set, frozenset)):
            candidates = raw_value
        else:
            logger.warning("ADMIN_ALLOWED_EMAILS has unsupported configuration type; failing closed.")
            return frozenset()

        valid_emails = set()
        for entry in candidates:
            if not isinstance(entry, str):
                logger.warning("Ignored non-string entry in ADMIN_ALLOWED_EMAILS.")
                continue
            cleaned = entry.strip()
            if not cleaned:
                continue
            if '*' in cleaned or cleaned.startswith('@') or ' ' in cleaned:
                logger.warning("Ignored wildcard or malformed pattern in ADMIN_ALLOWED_EMAILS.")
                continue
            normalized = cls.normalize_email(cleaned)
            try:
                validate_email(normalized)
            except DjangoValidationError:
                logger.warning("Ignored malformed email address in ADMIN_ALLOWED_EMAILS.")
                continue
            if normalized in valid_emails:
                logger.warning("Ignored duplicate normalized email in ADMIN_ALLOWED_EMAILS.")
                continue
            valid_emails.add(normalized)

        return frozenset(valid_emails)

    @classmethod
    def get_env_allowed_emails(cls) -> FrozenSet[str]:
        raw = getattr(settings, 'ADMIN_ALLOWED_EMAILS', '')
        return cls.parse_allowed_emails(raw)

    @classmethod
    def is_env_allowed(cls, email: Optional[str]) -> bool:
        normalized = cls.normalize_email(email)
        if not normalized:
            return False
        allowed = cls.get_env_allowed_emails()
        if not allowed:
            return False
        return normalized in allowed

    @classmethod
    def is_db_allowed(cls, email: Optional[str], now=None, *, lock_row: bool = False) -> bool:
        normalized = cls.normalize_email(email)
        if not normalized:
            return False
        check_now = now or timezone.now()
        try:
            qs = AdminEmailAllowlist.objects.using('default')
            if lock_row and connections['default'].in_atomic_block:
                qs = qs.select_for_update()
            entry = qs.filter(normalized_email=normalized, is_enabled=True).first()
        except (DatabaseError, Exception):
            logger.exception("Admin DB allowlist lookup failed; failing closed.")
            return False

        if entry is None:
            return False
        if entry.expires_at is not None and entry.expires_at <= check_now:
            return False
        return True

    @classmethod
    def authorize_admin(cls, user, *, lock_allowlist: bool = False) -> Tuple[bool, str]:
        """Evaluate complete dual-source authorization policy and return (allowed, internal_code)."""
        if not user or not getattr(user, 'is_authenticated', False):
            return False, 'UNAUTHENTICATED'

        if not getattr(user, 'is_active', False):
            return False, 'INACTIVE_ACCOUNT'

        if getattr(user, 'deletion_scheduled_for', None):
            from apps.users.services.user_service import UserService

            if UserService.finalize_scheduled_deletion_if_due(user):
                return False, 'INACTIVE_ACCOUNT'

        if getattr(user, 'is_demo', False):
            return False, 'DEMO_ACCOUNT_FORBIDDEN'

        if getattr(settings, 'REQUIRE_VERIFIED_EMAIL_FOR_API', False):
            if not getattr(user, 'is_email_verified', False):
                return False, 'EMAIL_NOT_VERIFIED'

        if not getattr(user, 'is_staff', False):
            return False, 'NOT_STAFF'

        email = getattr(user, 'email', '')
        if not cls.is_env_allowed(email):
            return False, 'ENV_ALLOWLIST_DENIED'

        if not cls.is_db_allowed(email, lock_row=lock_allowlist):
            return False, 'DB_ALLOWLIST_DENIED'

        return True, 'OK'

    @classmethod
    def require_authorized_admin(cls, user) -> None:
        """Enforce full dual-source admin authorization in backend services."""
        allowed, code = cls.authorize_admin(user, lock_allowlist=True)
        if not allowed:
            logger.warning(
                "Administrative service authorization denied: user_id=%s reason_code=%s",
                getattr(user, 'id', None),
                code,
            )
            raise PermissionDenied(GENERIC_ADMIN_DENIAL_MESSAGE)

    @classmethod
    def require_authorized_superuser(cls, user) -> None:
        """Enforce full dual-source authorization plus active superuser privilege."""
        cls.require_authorized_admin(user)
        if not getattr(user, 'is_superuser', False):
            logger.warning(
                "Superuser-only administrative operation denied: user_id=%s",
                getattr(user, 'id', None),
            )
            raise PermissionDenied(GENERIC_ADMIN_DENIAL_MESSAGE)
