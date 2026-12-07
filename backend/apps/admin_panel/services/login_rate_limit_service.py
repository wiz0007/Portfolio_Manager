"""Atomic database-backed brute-force rate limiter for Django Admin login (/admin/login/)."""
from datetime import timedelta
from typing import Optional, Tuple

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.admin_panel.models import AdminLoginRateLimit
from apps.admin_panel.services.authorization_service import AdminAuthorizationService


class AdminLoginRateLimitService:
    """
    Shared cross-worker rate limiter backed by `AdminLoginRateLimit` on `'default'`.
    Uses row locking (`select_for_update`) so concurrent workers enforce consistent
    IP and normalized-email limits with progressive non-permanent cooldowns.
    """

    WINDOW_SECONDS = 300
    IP_MAX_ATTEMPTS = 10
    EMAIL_MAX_ATTEMPTS = 5
    PROGRESSIVE_COOLDOWNS = (30, 60, 300, 900)

    @classmethod
    def _window_delta(cls) -> timedelta:
        seconds = int(getattr(settings, 'ADMIN_LOGIN_RATE_LIMIT_WINDOW_SECONDS', cls.WINDOW_SECONDS))
        return timedelta(seconds=max(seconds, 1))

    @classmethod
    def _max_attempts_for(cls, bucket_type: str) -> int:
        if bucket_type == AdminLoginRateLimit.BucketType.IP:
            return int(getattr(settings, 'ADMIN_LOGIN_IP_MAX_ATTEMPTS', cls.IP_MAX_ATTEMPTS))
        return int(getattr(settings, 'ADMIN_LOGIN_EMAIL_MAX_ATTEMPTS', cls.EMAIL_MAX_ATTEMPTS))

    @classmethod
    def _cooldown_for_violation(cls, violation_count: int) -> timedelta:
        idx = min(max(violation_count - 1, 0), len(cls.PROGRESSIVE_COOLDOWNS) - 1)
        return timedelta(seconds=cls.PROGRESSIVE_COOLDOWNS[idx])

    @staticmethod
    def extract_client_ip(request) -> str:
        xff = request.META.get('HTTP_X_FORWARDED_FOR', '').strip()
        if xff:
            first_hop = xff.split(',')[0].strip()
            if first_hop:
                return first_hop[:64]
        return (request.META.get('REMOTE_ADDR') or 'unknown')[:64]

    @classmethod
    def _build_buckets(cls, client_ip: Optional[str], submitted_email: Optional[str]):
        buckets = []
        ip_norm = (client_ip or 'unknown').strip().lower()
        buckets.append((f'ip:{ip_norm}', AdminLoginRateLimit.BucketType.IP))

        email_norm = AdminAuthorizationService.normalize_email(submitted_email)
        if not email_norm and submitted_email:
            email_norm = str(submitted_email).strip().lower()[:180]
        if email_norm:
            buckets.append((f'email:{email_norm}', AdminLoginRateLimit.BucketType.EMAIL))
        return buckets

    @classmethod
    def is_blocked(cls, *, client_ip: Optional[str], submitted_email: Optional[str], now=None) -> Tuple[bool, int]:
        """Check whether IP or email bucket is currently in cooldown. Returns (blocked, retry_after_sec)."""
        check_now = now or timezone.now()
        buckets = cls._build_buckets(client_ip, submitted_email)
        keys = [k for k, _ in buckets]

        max_retry = 0
        rows = AdminLoginRateLimit.objects.using('default').filter(
            bucket_key__in=keys,
            blocked_until__gt=check_now,
        )
        for row in rows:
            remaining = int((row.blocked_until - check_now).total_seconds()) + 1
            if remaining > max_retry:
                max_retry = remaining

        return (max_retry > 0), max_retry

    @classmethod
    def record_failure(cls, *, client_ip: Optional[str], submitted_email: Optional[str], now=None) -> Tuple[bool, int]:
        """Atomically record a failed /admin/login/ attempt across IP and email buckets."""
        event_now = now or timezone.now()
        window = cls._window_delta()
        buckets = cls._build_buckets(client_ip, submitted_email)
        max_retry = 0

        for bucket_key, bucket_type in buckets:
            for attempt in range(2):
                try:
                    with transaction.atomic(using='default'):
                        row = (
                            AdminLoginRateLimit.objects.using('default')
                            .select_for_update()
                            .filter(bucket_key=bucket_key)
                            .first()
                        )
                        if row is None:
                            row = AdminLoginRateLimit.objects.using('default').create(
                                bucket_key=bucket_key,
                                bucket_type=bucket_type,
                                attempt_count=1,
                                violation_count=0,
                                window_started_at=event_now,
                            )
                        else:
                            if row.blocked_until and row.blocked_until > event_now:
                                remaining = int((row.blocked_until - event_now).total_seconds()) + 1
                                max_retry = max(max_retry, remaining)
                                break

                            if row.window_started_at + window <= event_now:
                                row.window_started_at = event_now
                                row.attempt_count = 1
                                row.blocked_until = None
                            else:
                                row.attempt_count += 1

                            limit = cls._max_attempts_for(bucket_type)
                            if row.attempt_count >= limit:
                                row.violation_count += 1
                                cooldown = cls._cooldown_for_violation(row.violation_count)
                                row.blocked_until = event_now + cooldown
                                row.attempt_count = 0
                                row.window_started_at = event_now
                                max_retry = max(max_retry, int(cooldown.total_seconds()))

                            row.save(
                                using='default',
                                update_fields=[
                                    'attempt_count',
                                    'violation_count',
                                    'window_started_at',
                                    'blocked_until',
                                    'updated_at',
                                ],
                            )
                        break
                except IntegrityError:
                    if attempt == 0:
                        continue
                    raise

        return (max_retry > 0), max_retry

    @classmethod
    def clear_buckets(cls, *, client_ip: Optional[str], submitted_email: Optional[str]) -> None:
        buckets = cls._build_buckets(client_ip, submitted_email)
        keys = [k for k, _ in buckets]
        AdminLoginRateLimit.objects.using('default').filter(bucket_key__in=keys).delete()
