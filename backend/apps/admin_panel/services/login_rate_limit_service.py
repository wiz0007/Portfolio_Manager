"""Atomic database-backed brute-force rate limiter for Django Admin login (/admin/login/)."""
import hashlib
import ipaddress
import logging
from datetime import timedelta
from typing import Iterable, Optional, Tuple

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.admin_panel.models import AdminLoginRateLimit
from apps.admin_panel.services.authorization_service import AdminAuthorizationService

logger = logging.getLogger(__name__)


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

    RETENTION_DAYS = 7

    @staticmethod
    def _parse_ip(raw_ip: Optional[str]) -> Optional[ipaddress.IPv4Address | ipaddress.IPv6Address]:
        if not raw_ip or not isinstance(raw_ip, str):
            return None
        cleaned = raw_ip.strip()
        if not cleaned or len(cleaned) > 64:
            return None
        # Strip optional brackets on IPv6 literals if present
        if cleaned.startswith('[') and ']' in cleaned:
            cleaned = cleaned[1:cleaned.index(']')]
        try:
            return ipaddress.ip_address(cleaned)
        except ValueError:
            return None

    @classmethod
    def _parse_trusted_proxies(cls, raw_proxies: Optional[Iterable[str]] = None):
        raw = getattr(settings, 'ADMIN_TRUSTED_PROXIES', ()) if raw_proxies is None else raw_proxies
        if isinstance(raw, str):
            candidates = [part.strip() for part in raw.split(',') if part.strip()]
        elif isinstance(raw, (list, tuple, set, frozenset)):
            candidates = [str(part).strip() for part in raw if str(part).strip()]
        else:
            candidates = []

        networks = []
        for entry in candidates:
            try:
                networks.append(ipaddress.ip_network(entry, strict=False))
            except ValueError:
                logger.warning("Ignored invalid ADMIN_TRUSTED_PROXIES network entry.")
        return tuple(networks)

    @classmethod
    def _is_trusted_proxy(
        cls,
        ip_obj: Optional[ipaddress.IPv4Address | ipaddress.IPv6Address],
        trusted_networks,
    ) -> bool:
        if ip_obj is None or not trusted_networks:
            return False
        return any(ip_obj in net for net in trusted_networks)

    @classmethod
    def extract_client_ip(cls, request) -> str:
        """
        Resolve client IP safely without trusting arbitrary X-Forwarded-For headers.
        Only walks X-Forwarded-For from right to left when REMOTE_ADDR belongs to an
        explicitly configured trusted proxy in `ADMIN_TRUSTED_PROXIES`.
        """
        remote_raw = (request.META.get('REMOTE_ADDR') or '').strip()
        remote_ip = cls._parse_ip(remote_raw)
        trusted_networks = cls._parse_trusted_proxies()

        if remote_ip is None:
            return 'unknown'

        if not cls._is_trusted_proxy(remote_ip, trusted_networks):
            return str(remote_ip)[:64]

        xff = (request.META.get('HTTP_X_FORWARDED_FOR') or '').strip()
        if not xff:
            return str(remote_ip)[:64]

        hops = [hop.strip() for hop in xff.split(',') if hop.strip()]
        last_valid_trusted = remote_ip
        for raw_hop in reversed(hops):
            hop_ip = cls._parse_ip(raw_hop)
            if hop_ip is None:
                # Malformed forwarded hop breaks trust chain; fail safe to last valid hop
                return str(last_valid_trusted)[:64]
            if cls._is_trusted_proxy(hop_ip, trusted_networks):
                last_valid_trusted = hop_ip
                continue
            return str(hop_ip)[:64]

        return str(last_valid_trusted)[:64]

    @classmethod
    def _build_buckets(cls, client_ip: Optional[str], submitted_email: Optional[str]):
        buckets = []
        ip_norm = (client_ip or 'unknown').strip().lower()
        buckets.append((f'ip:{ip_norm}', AdminLoginRateLimit.BucketType.IP))

        email_norm = AdminAuthorizationService.normalize_email(submitted_email)
        if not email_norm and submitted_email:
            email_norm = str(submitted_email).strip().lower()[:180]
        if email_norm:
            if len(email_norm) > 240:
                digest = hashlib.sha256(email_norm.encode('utf-8')).hexdigest()
                buckets.append((f'email_sha256:{digest}', AdminLoginRateLimit.BucketType.EMAIL))
            else:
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
        cls.cleanup_expired_buckets()

    @classmethod
    def cleanup_expired_buckets(
        cls,
        *,
        now=None,
        retention_days: Optional[int] = None,
    ) -> int:
        """Delete stale rate-limit records beyond configured retention to bound table growth."""
        check_now = now or timezone.now()
        days = (
            int(retention_days)
            if retention_days is not None
            else int(getattr(settings, 'ADMIN_LOGIN_RATE_LIMIT_RETENTION_DAYS', cls.RETENTION_DAYS))
        )
        cutoff = check_now - timedelta(days=max(days, 1))
        deleted_count, _ = (
            AdminLoginRateLimit.objects.using('default')
            .filter(
                window_started_at__lt=cutoff,
            )
            .filter(
                Q(blocked_until__isnull=True) | Q(blocked_until__lte=cutoff)
            )
            .delete()
        )
        return deleted_count
