"""Request correlation, structured logging filter, and private API cache-control middleware."""
import contextvars
import logging
import re
import uuid

_REQUEST_ID_CTX: contextvars.ContextVar[str] = contextvars.ContextVar('request_id', default='-')
_VALID_REQUEST_ID_RE = re.compile(r'^[A-Za-z0-9._-]{8,64}$')

PRIVATE_NO_STORE_PREFIXES = (
    '/api/v1/auth/',
    '/api/v1/users/',
    '/api/v1/dashboard/',
    '/api/v1/portfolios/',
    '/api/v1/investments/',
    '/api/v1/analytics/',
    '/api/v1/ai/',
    '/api/v1/watchlist',
    '/api/v1/notifications/',
    '/api/v1/admin/',
    '/api/v1/health/observability',
)


def get_current_request_id() -> str:
    """Return the active request correlation ID or '-' outside request scope."""
    return _REQUEST_ID_CTX.get()


class RequestIDLogFilter(logging.Filter):
    """Inject active correlation request_id onto every emitted LogRecord."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_current_request_id()
        return True


class RequestContextMiddleware:
    """
    Propagate or assign X-Request-ID across request lifecycle, structured logging,
    and responses, and enforce no-store caching on private customer financial routes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = (request.META.get('HTTP_X_REQUEST_ID') or '').strip()
        request_id = incoming if _VALID_REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex
        request.request_id = request_id

        token = _REQUEST_ID_CTX.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            _REQUEST_ID_CTX.reset(token)

        response['X-Request-ID'] = request_id

        path = getattr(request, 'path', '') or ''
        if any(path.startswith(prefix) for prefix in PRIVATE_NO_STORE_PREFIXES):
            if 'Cache-Control' not in response:
                response['Cache-Control'] = 'private, no-store, max-age=0'
            if 'Pragma' not in response:
                response['Pragma'] = 'no-cache'

        return response
