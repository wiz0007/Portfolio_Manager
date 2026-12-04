from django.core.cache import cache

DEFAULT_MAX_REQUESTS = 3
DEFAULT_WINDOW_SECONDS = 3600  # 1 hour


def check_atomic_rate_limit(
    cache_key: str,
    *,
    max_requests: int = DEFAULT_MAX_REQUESTS,
    window_seconds: int = DEFAULT_WINDOW_SECONDS,
) -> bool:
    """
    Enforces a fixed-window rate limit using atomic cache.add() and cache.incr().
    Compatible with both RedisCache and LocMemCache; multi-process deployments
    must configure a shared cache backend (e.g. Redis via REDIS_URL).
    Returns True if allowed, False if rate limited.
    """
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
