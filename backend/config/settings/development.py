import socket
import warnings
from urllib.parse import urlparse

from .base import *

DEBUG = True

ALLOWED_HOSTS = ['*']

CORS_ALLOW_ALL_ORIGINS = True


def _is_redis_reachable(redis_url: str, timeout: float = 0.2) -> bool:
    parsed = urlparse(redis_url)
    if parsed.scheme not in ('redis', 'rediss'):
        return True
    host = parsed.hostname or 'localhost'
    port = parsed.port or (6380 if parsed.scheme == 'rediss' else 6379)
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


if REDIS_URL and not _is_redis_reachable(REDIS_URL):
    warnings.warn(
        f"REDIS_URL ({REDIS_URL}) is unreachable in development; falling back to LocMemCache.",
        RuntimeWarning,
    )
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'portfolio-manager-default-cache',
        }
    }

