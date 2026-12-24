import hashlib
import logging
from datetime import date

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_insights.api.v1.serializers import (
    AIExplainRequestSerializer,
    AIExplainResponseSerializer,
    AIStatusResponseSerializer,
)
from apps.ai_insights.providers.openai_client import (
    AIAuthenticationError,
    AIIncompleteResponseError,
    AIInvalidRequestError,
    AIProviderException,
    AIRateLimitError,
    AIRefusalError,
    AITimeoutError,
)
from apps.ai_insights.services.insight_generator import AIInsightService
from apps.assets.models.investment import Investment
from apps.portfolios.models import Portfolio
from core.permissions import IsAuthenticatedAndEmailVerified
from core.throttling import TrustedProxyScopedRateThrottle

logger = logging.getLogger(__name__)

DEFAULT_DAILY_AI_QUOTA = 50
IDEMPOTENCY_TTL_SECONDS = 60


class AIExplainView(APIView):
    """
    Generate an educational, context-grounded AI explanation for portfolio or holding analytics.
    Enforces strict user ownership, rate throttling, atomic daily quotas,
    transparent request deduplication, and safe structured error normalization.
    """
    permission_classes = [IsAuthenticatedAndEmailVerified]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'ai_explain'

    @extend_schema(
        summary="Explain Portfolio Performance with AI",
        description=(
            "Generates a safe, non-advisory, context-grounded explanation of personal portfolio "
            "metrics, asset allocation, or holding performance using OpenAI Responses API."
        ),
        request=AIExplainRequestSerializer,
        responses={
            200: AIExplainResponseSerializer,
            400: "Invalid request payload or prompt refusal",
            404: "Portfolio or Investment not found or not owned by user",
            429: "OpenAI rate limit or daily user quota exceeded",
            502: "OpenAI upstream communication failure or incomplete response",
            504: "OpenAI request timed out",
        },
        tags=["AI Insights"],
    )
    def post(self, request):
        if not getattr(settings, 'AI_INSIGHTS_ENABLED', False):
            return Response(
                {
                    'error': {
                        'code': 'AI_FEATURE_DISABLED',
                        'message': 'AI financial explanations are temporarily suspended.',
                    }
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = AIExplainRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = request.user
        max_daily_quota = getattr(settings, 'AI_DAILY_QUOTA_PER_USER', DEFAULT_DAILY_AI_QUOTA)

        # 1. Check Idempotency / Transparent Request Deduplication before reserving quota
        idempotency_hdr = request.headers.get('Idempotency-Key')
        if idempotency_hdr:
            clean_hdr = idempotency_hdr.strip()
            if len(clean_hdr) > 256:
                return Response(
                    {'error': {'code': 'INVALID_IDEMPOTENCY_KEY', 'message': 'Idempotency-Key exceeds maximum length.'}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            hdr_hash = hashlib.sha256(clean_hdr.encode('utf-8')).hexdigest()
            idemp_key = f"ai_idemp:{user.id}:hdr:{hdr_hash}"
        else:
            # Deterministic hash of request parameters to guard against rapid double-clicks
            sig = (
                f"{user.id}:{data['portfolio_id']}:{data.get('investment_id')}:"
                f"{data['question']}:{data.get('as_of_date')}:{data.get('focus_area')}"
            )
            raw_hash = hashlib.sha256(sig.encode('utf-8')).hexdigest()
            idemp_key = f"ai_idemp:{user.id}:{raw_hash}"

        cached_response = cache.get(idemp_key)
        if cached_response:
            resp = Response(cached_response, status=status.HTTP_200_OK)
            resp['X-Idempotent-Replay'] = 'true'
            return resp

        # 2. Verify portfolio & investment ownership before consuming daily quota
        portfolio = get_object_or_404(Portfolio, id=data['portfolio_id'], user=user)

        investment = None
        if data.get('investment_id'):
            investment = get_object_or_404(
                Investment,
                id=data['investment_id'],
                portfolio=portfolio,
                user=user,
                is_visible=True,
            )

        # 3. Atomically reserve one slot from the user's daily quota
        daily_cache_key = f"ai_quota:{user.id}:{date.today().isoformat()}"
        cache.add(daily_cache_key, 0, timeout=86400)
        try:
            new_daily_usage = cache.incr(daily_cache_key)
        except ValueError:
            cache.set(daily_cache_key, 1, timeout=86400)
            new_daily_usage = 1
        if new_daily_usage > max_daily_quota:
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': 'AI_QUOTA_EXCEEDED',
                        'message': (
                            f"Daily AI explanation quota of {max_daily_quota} requests reached for your account. "
                            "Quota resets at 00:00 UTC."
                        ),
                    }
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        ai_service = AIInsightService()

        try:
            explanation_schema, usage_info = ai_service.explain_portfolio(
                user=user,
                portfolio=portfolio,
                question=data['question'],
                investment=investment,
                focus_area=data.get('focus_area'),
                as_of_date=data.get('as_of_date'),
            )

            if not usage_info.get('is_configured', True):
                try:
                    cache.decr(daily_cache_key)
                except ValueError:
                    pass
                remaining_quota = max(0, max_daily_quota - (new_daily_usage - 1))
            else:
                remaining_quota = max(0, max_daily_quota - new_daily_usage)

            usage_info['daily_quota_remaining'] = remaining_quota

            response_data = {
                'explanation': explanation_schema.model_dump(),
                'usage': usage_info,
            }

            # Cache successful result for idempotency window
            cache.set(idemp_key, response_data, timeout=IDEMPOTENCY_TTL_SECONDS)

            return Response(response_data, status=status.HTTP_200_OK)

        except AIRateLimitError as e:
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': 'AI explanation service is currently experiencing high demand. Please try again shortly.',
                    }
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        except AITimeoutError as e:
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': 'AI explanation request timed out. Please try asking a more focused question.',
                    }
                },
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )
        except AIRefusalError as e:
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': str(e),
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AIIncompleteResponseError as e:
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': 'OpenAI generated an incomplete explanation due to output length limits.',
                    }
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except AIAuthenticationError as e:
            logger.error("AI authentication failure: %s", str(e))
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': 'AI provider authentication failed on the server. Please check server configuration.',
                    }
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except AIInvalidRequestError as e:
            logger.warning("AI invalid request error: %s", str(e))
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': 'Invalid request parameters for AI explanation.',
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AIProviderException as e:
            logger.error("AI provider unexpected error: %s", str(e))
            try:
                cache.decr(daily_cache_key)
            except ValueError:
                pass
            return Response(
                {
                    'error': {
                        'code': e.code,
                        'message': 'Unable to complete AI explanation due to an upstream service issue.',
                    }
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )


class AIStatusView(APIView):
    """
    Check if AI insights are configured and active on the server.
    """
    permission_classes = [IsAuthenticatedAndEmailVerified]
    throttle_classes = [TrustedProxyScopedRateThrottle]
    throttle_scope = 'ai_explain'

    @extend_schema(
        summary="Check AI Provider Status",
        description="Returns whether the OpenAI API key is configured and which model is selected.",
        responses={200: AIStatusResponseSerializer},
        tags=["AI Insights"],
    )
    def get(self, request):
        ai_enabled = getattr(settings, 'AI_INSIGHTS_ENABLED', False)
        if not ai_enabled:
            return Response(
                {
                    'enabled': False,
                    'status': 'disabled',
                    'code': 'AI_FEATURE_DISABLED',
                    'message': 'AI insights are currently suspended.',
                    'is_configured': False,
                    'model': getattr(settings, 'OPENAI_MODEL', 'gpt-4o-mini'),
                    'daily_quota': getattr(settings, 'AI_DAILY_QUOTA_PER_USER', DEFAULT_DAILY_AI_QUOTA),
                },
                status=status.HTTP_200_OK,
            )
        service = AIInsightService()
        return Response(
            {
                'enabled': True,
                'status': 'enabled',
                'code': 'AI_FEATURE_ENABLED',
                'message': 'AI insights are active.',
                'is_configured': service.is_configured,
                'model': getattr(settings, 'OPENAI_MODEL', 'gpt-4o-mini'),
                'daily_quota': getattr(settings, 'AI_DAILY_QUOTA_PER_USER', DEFAULT_DAILY_AI_QUOTA),
            },
            status=status.HTTP_200_OK,
        )
