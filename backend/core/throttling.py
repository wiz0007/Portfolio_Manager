"""DRF throttling classes with optional trusted-proxy X-Forwarded-For verification."""
from django.conf import settings
from rest_framework.throttling import ScopedRateThrottle


class TrustedProxyScopedRateThrottle(ScopedRateThrottle):
    """
    ScopedRateThrottle that verifies proxy hops against ADMIN_TRUSTED_PROXIES
    when configured, preventing X-Forwarded-For rate-limit evasion.
    """

    def get_ident(self, request):
        if getattr(settings, 'ADMIN_TRUSTED_PROXIES', ()):
            from apps.admin_panel.services.login_rate_limit_service import (
                AdminLoginRateLimitService,
            )

            ident = AdminLoginRateLimitService.extract_client_ip(request)
            if ident and ident != 'unknown':
                return ident
        return super().get_ident(request)
