from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone

DEFAULT_MAX_REQUESTS = 3
DEFAULT_WINDOW_SECONDS = 3600  # 1 hour


def _check_db_atomic_rate_limit(
    bucket_key: str,
    *,
    max_requests: int,
    window_seconds: int,
) -> bool:
    from apps.users.models.rate_limit import SharedRateLimit

    now = timezone.now()
    window = timedelta(seconds=max(window_seconds, 1))
    clean_key = str(bucket_key)[:255]

    for attempt in range(2):
        try:
            with transaction.atomic(using='default'):
                row = (
                    SharedRateLimit.objects.using('default')
                    .select_for_update()
                    .filter(bucket_key=clean_key)
                    .first()
                )
                if row is None:
                    SharedRateLimit.objects.using('default').create(
                        bucket_key=clean_key,
                        attempt_count=1,
                        window_started_at=now,
                    )
                    return True

                if row.window_started_at + window <= now:
                    row.window_started_at = now
                    row.attempt_count = 1
                else:
                    row.attempt_count += 1
                allowed = row.attempt_count <= max_requests
                row.save(using='default', update_fields=['attempt_count', 'window_started_at', 'updated_at'])
                return allowed
        except IntegrityError:
            if attempt == 0:
                continue
            raise
    return False


def check_atomic_rate_limit(
    cache_key: str,
    *,
    max_requests: int = DEFAULT_MAX_REQUESTS,
    window_seconds: int = DEFAULT_WINDOW_SECONDS,
    force_db: bool = False,
) -> bool:
    """
    Enforces a fixed-window rate limit using shared atomic storage.
    Uses RedisCache (`cache.add` / `cache.incr`) when REDIS_URL is active, and
    automatically uses the row-locked operational database (`SharedRateLimit`)
    when running multi-worker/production without Redis rather than process-local LocMemCache.
    """
    is_locmem = cache.__class__.__name__ == 'LocMemCache'
    use_db = force_db or (is_locmem and not getattr(settings, 'TESTING', False))
    if use_db:
        return _check_db_atomic_rate_limit(
            cache_key, max_requests=max_requests, window_seconds=window_seconds
        )

    for _ in range(2):
        # Atomically initialize counter only if absent so concurrent callers cannot collide.
        if cache.add(cache_key, 1, timeout=window_seconds):
            return True
        try:
            attempts = cache.incr(cache_key)
            return attempts <= max_requests
        except ValueError:
            # Key expired between add() and incr(); retry initialization cleanly.
            continue

    return False


def is_rate_limit_exceeded(
    cache_key: str,
    *,
    max_requests: int = DEFAULT_MAX_REQUESTS,
    window_seconds: int = DEFAULT_WINDOW_SECONDS,
    force_db: bool = False,
) -> bool:
    """Read-only check indicating whether the bucket has already reached max_requests."""
    is_locmem = cache.__class__.__name__ == 'LocMemCache'
    use_db = force_db or (is_locmem and not getattr(settings, 'TESTING', False))
    if use_db:
        from apps.users.models.rate_limit import SharedRateLimit

        now = timezone.now()
        window = timedelta(seconds=max(window_seconds, 1))
        clean_key = str(cache_key)[:255]
        row = SharedRateLimit.objects.using('default').filter(bucket_key=clean_key).first()
        if row is None or row.window_started_at + window <= now:
            return False
        return row.attempt_count >= max_requests

    attempts = cache.get(cache_key)
    return isinstance(attempts, int) and attempts >= max_requests


def reset_atomic_rate_limit(cache_key: str, *, force_db: bool = False) -> None:
    """Clear rate-limit bucket on successful authentication."""
    is_locmem = cache.__class__.__name__ == 'LocMemCache'
    use_db = force_db or (is_locmem and not getattr(settings, 'TESTING', False))
    if use_db:
        from apps.users.models.rate_limit import SharedRateLimit

        SharedRateLimit.objects.using('default').filter(bucket_key=str(cache_key)[:255]).delete()
        return
    cache.delete(cache_key)
