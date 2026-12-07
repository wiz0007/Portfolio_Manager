"""Rate-limited Django Admin authentication wrapper view (/admin/login/)."""
import logging

from django.contrib import admin
from django.contrib.auth import logout
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters

from apps.admin_panel.services.authorization_service import (
    GENERIC_ADMIN_DENIAL_MESSAGE,
    AdminAuthorizationService,
)
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService

logger = logging.getLogger(__name__)


@method_decorator(sensitive_post_parameters('password'), name='dispatch')
@method_decorator(never_cache, name='dispatch')
class ThrottledAdminLoginView(View):
    """
    Wraps `admin.site.login` with atomic PostgreSQL-backed brute-force rate limiting
    across both client IP and normalized email, plus dual-source allowlist enforcement.
    """

    def _apply_no_store_headers(self, response: HttpResponse) -> HttpResponse:
        response['Cache-Control'] = 'private, no-store'
        response['Pragma'] = 'no-cache'
        return response

    def get(self, request, *args, **kwargs):
        response = admin.site.login(request)
        return self._apply_no_store_headers(response)

    def post(self, request, *args, **kwargs):
        client_ip = AdminLoginRateLimitService.extract_client_ip(request)
        submitted_email = request.POST.get('username', '')

        blocked, retry_after = AdminLoginRateLimitService.is_blocked(
            client_ip=client_ip,
            submitted_email=submitted_email,
        )
        if blocked:
            logger.warning("Django Admin login blocked due to brute-force cooldown.")
            response = HttpResponse(
                "Too many login attempts. Please try again later.",
                status=429,
            )
            response['Retry-After'] = str(retry_after)
            return self._apply_no_store_headers(response)

        response = admin.site.login(request)
        user = getattr(request, 'user', None)
        allowed, _ = AdminAuthorizationService.authorize_admin(user)

        if response.status_code in (301, 302) and user is not None and user.is_authenticated and allowed:
            AdminLoginRateLimitService.clear_buckets(
                client_ip=client_ip,
                submitted_email=submitted_email,
            )
            return self._apply_no_store_headers(response)

        if user is not None and user.is_authenticated and not allowed:
            logout(request)
            AdminLoginRateLimitService.record_failure(
                client_ip=client_ip,
                submitted_email=submitted_email,
            )
            denied = HttpResponse(GENERIC_ADMIN_DENIAL_MESSAGE, status=403)
            return self._apply_no_store_headers(denied)

        AdminLoginRateLimitService.record_failure(
            client_ip=client_ip,
            submitted_email=submitted_email,
        )
        return self._apply_no_store_headers(response)
