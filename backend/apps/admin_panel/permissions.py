"""Dedicated DRF permissions for administrative endpoints with generic external denial."""
import logging

from rest_framework.permissions import BasePermission

from apps.admin_panel.services.authorization_service import (
    GENERIC_ADMIN_DENIAL_MESSAGE,
    AdminAuthorizationService,
)

logger = logging.getLogger(__name__)


class IsAdminStaffUser(BasePermission):
    """
    Authorize only authenticated, active staff users satisfying BOTH
    environment (`ADMIN_ALLOWED_EMAILS`) and database (`AdminEmailAllowlist`)
    allowlists plus the applicable email-verification policy.
    """

    message = GENERIC_ADMIN_DENIAL_MESSAGE

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False

        allowed, reason_code = AdminAuthorizationService.authorize_admin(user)
        if not allowed:
            logger.warning(
                "Admin API permission denied: user_id=%s path=%s reason_code=%s",
                getattr(user, 'id', None),
                getattr(request, 'path', ''),
                reason_code,
            )
            self.message = GENERIC_ADMIN_DENIAL_MESSAGE
            return False
        return True
