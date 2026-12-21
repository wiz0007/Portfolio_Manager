"""Operational database models for administrative audit logging, allowlisting, and login throttling."""
import contextvars
import uuid
from contextlib import contextmanager

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

MAX_AUDIT_REASON_LENGTH = 500

_ALLOWLIST_WRITE_SCOPE: contextvars.ContextVar[bool] = contextvars.ContextVar(
    '_allowlist_write_scope',
    default=False,
)
_AUDIT_WRITE_SCOPE: contextvars.ContextVar[bool] = contextvars.ContextVar(
    '_audit_write_scope',
    default=False,
)


@contextmanager
def allowlist_service_write_scope():
    """Authorize controlled AdminEmailAllowlist writes strictly inside AdminAllowlistService."""
    token = _ALLOWLIST_WRITE_SCOPE.set(True)
    try:
        yield
    finally:
        _ALLOWLIST_WRITE_SCOPE.reset(token)


@contextmanager
def audit_service_write_scope():
    """Authorize controlled AdminAuditLog creation strictly inside AdminAuditService."""
    token = _AUDIT_WRITE_SCOPE.set(True)
    try:
        yield
    finally:
        _AUDIT_WRITE_SCOPE.reset(token)


class AdminAuditLogQuerySet(models.QuerySet):
    """Enforce append-only immutability across QuerySet bulk operations."""

    def update(self, **kwargs):
        raise ValidationError("Administrative audit logs are append-only and cannot be modified.")

    def delete(self):
        raise ValidationError("Administrative audit logs cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Administrative audit logs are append-only and cannot be bulk-updated.")


class AdminAuditLogManager(models.Manager):
    def get_queryset(self):
        return AdminAuditLogQuerySet(self.model, using=self._db)

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError("Bulk creation of AdminAuditLog records is prohibited; use AdminAuditService.")


class AdminAuditLog(models.Model):
    """
    Immutable administrative action and read-access audit trail.
    Uses a generic target reference (`target_type`, `target_id`) so audit records
    remain intact even if the underlying target record is archived or deleted.
    """

    class ActorType(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrator'
        SYSTEM = 'SYSTEM', 'System Process'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='admin_audit_logs',
        null=True,
        blank=True,
        db_index=True,
    )
    actor_type = models.CharField(
        max_length=16,
        choices=ActorType.choices,
        default=ActorType.ADMIN,
        db_index=True,
    )
    action = models.CharField(max_length=120, db_index=True)
    target_type = models.CharField(max_length=120, db_index=True)
    target_id = models.CharField(max_length=128, db_index=True)
    changes = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    objects = AdminAuditLogManager()

    class Meta:
        db_table = 'admin_audit_logs'
        verbose_name = 'admin audit log'
        verbose_name_plural = 'admin audit logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['actor', '-created_at'], name='audit_actor_created_idx'),
            models.Index(fields=['target_type', 'target_id', '-created_at'], name='audit_target_idx'),
            models.Index(fields=['action', '-created_at'], name='audit_action_created_idx'),
        ]

    def clean(self):
        super().clean()
        if not self.action or not self.action.strip():
            raise ValidationError({'action': 'Audit action is required.'})
        if not self.target_type or not self.target_type.strip():
            raise ValidationError({'target_type': 'Target type is required.'})
        if self.target_id is None or not str(self.target_id).strip():
            raise ValidationError({'target_id': 'Target ID is required.'})
        if self.reason and len(str(self.reason)) > MAX_AUDIT_REASON_LENGTH:
            raise ValidationError({'reason': f'Audit reason cannot exceed {MAX_AUDIT_REASON_LENGTH} characters.'})

        if self.actor_type == self.ActorType.ADMIN:
            if not self.actor_id or self.actor is None:
                raise ValidationError({'actor': 'Administrative audit entries require a real authenticated actor.'})
            if not getattr(self.actor, 'is_staff', False):
                raise ValidationError({'actor': 'Administrative audit actor must have staff privileges.'})
            if getattr(self.actor, 'is_demo', False) or not getattr(self.actor, 'is_active', False):
                raise ValidationError({'actor': 'Inactive or demo accounts cannot create administrative audit entries.'})
        elif self.actor_type == self.ActorType.SYSTEM:
            if self.actor_id is not None:
                raise ValidationError({'actor': 'System audit entries must not invent or attach an admin actor.'})

    def save(self, *args, **kwargs):
        using = kwargs.get('using')
        if using and using != 'default':
            raise ValidationError("AdminAuditLog records may only be stored in the operational ('default') database.")

        if not self._state.adding and self.pk:
            raise ValidationError("Administrative audit logs are append-only and cannot be modified.")

        if not _AUDIT_WRITE_SCOPE.get():
            raise ValidationError("AdminAuditLog creation must go through AdminAuditService.")

        self.full_clean()
        kwargs.setdefault('using', 'default')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Administrative audit logs cannot be deleted.")

    def __str__(self) -> str:
        actor_label = self.actor.email if self.actor_id else 'SYSTEM'
        return f"[{self.created_at.isoformat()}] {actor_label}: {self.action} on {self.target_type}:{self.target_id}"


class AdminEmailAllowlistQuerySet(models.QuerySet):
    """Prevent silent bulk updates/deletes that bypass centralized allowlist auditing."""

    def update(self, **kwargs):
        raise ValidationError("Bulk updates on AdminEmailAllowlist must go through AdminAllowlistService.")

    def delete(self):
        raise ValidationError("Bulk deletes on AdminEmailAllowlist must go through AdminAllowlistService.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Bulk updates on AdminEmailAllowlist must go through AdminAllowlistService.")


class AdminEmailAllowlistManager(models.Manager):
    def get_queryset(self):
        return AdminEmailAllowlistQuerySet(self.model, using=self._db)

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError("Bulk creation on AdminEmailAllowlist must go through AdminAllowlistService.")


class AdminEmailAllowlist(models.Model):
    """
    Source B (Operational DB) of the dual-source administrator email allowlist.
    An authenticated active staff user must exist in BOTH ADMIN_ALLOWED_EMAILS (ENV)
    and an enabled, non-expired row in this table to access administrative surfaces.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=255)
    normalized_email = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
        editable=False,
    )
    is_enabled = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_admin_allowlists',
    )
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    reason = models.TextField(blank=True, default='')

    objects = AdminEmailAllowlistManager()

    class Meta:
        db_table = 'admin_email_allowlist'
        verbose_name = 'admin email allowlist'
        verbose_name_plural = 'admin email allowlist'
        ordering = ['normalized_email']

    @staticmethod
    def normalize_email_value(value: str) -> str:
        if not value or '@' not in str(value):
            return str(value or '').strip().lower()
        local, domain = str(value).strip().rsplit('@', 1)
        return f"{local.strip()}@{domain.strip().lower()}".lower()

    def is_currently_valid(self, now=None) -> bool:
        if not self.is_enabled:
            return False
        if self.expires_at is not None and self.expires_at <= (now or timezone.now()):
            return False
        return True

    def clean(self):
        from django.core.validators import validate_email

        super().clean()
        if not self.email or '*' in self.email or ' ' in self.email.strip():
            raise ValidationError({'email': 'Enter a valid administrator email address without wildcards or spaces.'})
        self.email = self.email.strip()
        self.normalized_email = self.normalize_email_value(self.email)
        validate_email(self.normalized_email)

    def save(self, *args, **kwargs):
        using = kwargs.get('using')
        if using and using != 'default':
            raise ValidationError("AdminEmailAllowlist records may only be stored in the operational ('default') database.")
        if not _ALLOWLIST_WRITE_SCOPE.get():
            raise ValidationError("AdminEmailAllowlist mutations must go through AdminAllowlistService.")
        self.full_clean()
        kwargs.setdefault('using', 'default')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        using = kwargs.get('using')
        if using and using != 'default':
            raise ValidationError("AdminEmailAllowlist records may only be stored in the operational ('default') database.")
        if not _ALLOWLIST_WRITE_SCOPE.get():
            raise ValidationError("AdminEmailAllowlist deletions must go through AdminAllowlistService.")
        kwargs.setdefault('using', 'default')
        return super().delete(*args, **kwargs)

    def __str__(self) -> str:
        state = 'ENABLED' if self.is_enabled else 'DISABLED'
        return f"{self.normalized_email} ({state})"


class AdminLoginRateLimit(models.Model):
    """
    Atomic, cross-worker rate-limiting bucket stored in the operational database
    to protect /admin/login/ against brute-force and distributed credential attacks.
    """

    class BucketType(models.TextChoices):
        IP = 'IP', 'Client IP'
        EMAIL = 'EMAIL', 'Submitted Email'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bucket_key = models.CharField(max_length=255, unique=True, db_index=True)
    bucket_type = models.CharField(max_length=16, choices=BucketType.choices, db_index=True)
    attempt_count = models.PositiveIntegerField(default=0)
    violation_count = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField(default=timezone.now)
    blocked_until = models.DateTimeField(null=True, blank=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'admin_login_rate_limits'
        verbose_name = 'admin login rate limit'
        verbose_name_plural = 'admin login rate limits'
