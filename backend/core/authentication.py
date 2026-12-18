from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed


class EnforcedSessionAuthentication(SessionAuthentication):
    """
    SessionAuthentication that provides an authenticate_header.
    This ensures DRF returns HTTP 401 Unauthorized (instead of HTTP 403 Forbidden)
    when an unauthenticated request attempts to access an IsAuthenticated endpoint.
    """

    def authenticate(self, request):
        auth_result = super().authenticate(request)
        if auth_result is None:
            return None
        user, auth = auth_result
        if getattr(user, 'deletion_scheduled_for', None):
            from apps.users.services.user_service import UserService

            if UserService.finalize_scheduled_deletion_if_due(user):
                raise AuthenticationFailed('This account has been deactivated after its deletion cooldown.')
        return (user, auth)

    def authenticate_header(self, request):
        return 'Session realm="api"'


class EnforcedSessionScheme(OpenApiAuthenticationExtension):
    target_class = 'core.authentication.EnforcedSessionAuthentication'
    name = 'cookieAuth'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'apiKey',
            'in': 'cookie',
            'name': 'sessionid',
        }
