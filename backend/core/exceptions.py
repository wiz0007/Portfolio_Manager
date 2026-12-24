"""Centralized DRF exception handler injecting correlation IDs and masking 500 leaks."""
import logging

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from core.middleware import get_current_request_id

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Delegate known DRF exceptions while tagging dict error bodies and response headers
    with request_id, and catch unexpected unhandled API errors in production with a safe 500 payload.
    """
    request = context.get('request') if isinstance(context, dict) else None
    request_id = getattr(request, 'request_id', None) or get_current_request_id()

    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, 'message_dict'):
            exc = DRFValidationError(exc.message_dict)
        elif hasattr(exc, 'messages'):
            detail = exc.messages[0] if len(exc.messages) == 1 else list(exc.messages)
            exc = DRFValidationError({'detail': detail})
        else:
            exc = DRFValidationError({'detail': str(exc)})

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API exception [request_id=%s]", request_id, exc_info=exc)
        if getattr(settings, 'DEBUG', False) or getattr(settings, 'TESTING', False):
            return None
        response = Response(
            {
                'detail': 'An unexpected server error occurred. Reference the request ID when reporting.',
                'request_id': request_id,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    elif isinstance(response.data, dict) and 'request_id' not in response.data:
        response.data['request_id'] = request_id

    response['X-Request-ID'] = request_id
    return response
