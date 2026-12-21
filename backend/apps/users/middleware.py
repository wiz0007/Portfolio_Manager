"""Concurrency-safe, throttled user activity tracking middleware."""
import logging
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.users.models import User

logger = logging.getLogger(__name__)


class UserActivityTrackingMiddleware:
    """
    Records meaningful authenticated application activity on User.last_activity_at
    using a database-side conditional update throttled to at most once every 5 minutes.

    Excludes anonymous requests, failed responses, health checks, static/schema
    endpoints, admin polling/endpoints, auth lifecycle endpoints, and background polls.
    """

    THROTTLE_INTERVAL = timedelta(minutes=5)

    EXCLUDED_PATH_PREFIXES = (
        '/api/v1/health',
        '/api/v1/admin',
        '/api/v1/auth/csrf',
        '/api/v1/auth/login',
        '/api/v1/auth/logout',
        '/admin',
        '/static',
        '/media',
        '/api/schema',
        '/api/docs',
        '/api/redoc',
    )

    POLLING_GET_PREFIXES = (
        '/api/v1/notifications',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        self._maybe_record_activity(request, response)
        return response

    @classmethod
    def should_track(cls, request, response) -> bool:
        if getattr(response, 'status_code', 500) >= 400:
            return False

        user = getattr(request, 'user', None)
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        if not getattr(user, 'is_active', False) or not getattr(user, 'pk', None):
            return False

        path = getattr(request, 'path', '') or ''
        for prefix in cls.EXCLUDED_PATH_PREFIXES:
            if path.startswith(prefix):
                return False

        if request.headers.get('X-Background-Poll', '').lower() in ('1', 'true', 'yes'):
            return False
        if request.GET.get('poll', '').lower() in ('1', 'true', 'yes'):
            return False

        if request.method == 'GET':
            for prefix in cls.POLLING_GET_PREFIXES:
                if path.startswith(prefix):
                    return False
            if path.startswith('/api/v1/market-data/series/') and path.endswith('/version/'):
                return False

        return True

    @classmethod
    def _maybe_record_activity(cls, request, response) -> None:
        if not cls.should_track(request, response):
            return

        now = timezone.now()
        user = request.user
        # Fast in-memory check avoids unnecessary DB update when recently updated.
        last_seen = getattr(user, 'last_activity_at', None)
        if last_seen is not None and last_seen >= (now - cls.THROTTLE_INTERVAL):
            return

        cutoff = now - cls.THROTTLE_INTERVAL
        try:
            updated = (
                User.objects.using('default')
                .filter(pk=user.pk, is_active=True)
                .filter(Q(last_activity_at__isnull=True) | Q(last_activity_at__lt=cutoff))
                .update(last_activity_at=now)
            )
            if updated:
                user.last_activity_at = now
        except Exception:
            # Activity tracking must remain fail-safe and never disrupt customer requests or leak PII.
            logger.warning("Failed to record user activity timestamp due to operational database error.")
