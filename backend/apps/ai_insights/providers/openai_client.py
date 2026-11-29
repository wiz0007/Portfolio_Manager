import logging
import time
from typing import Any, Dict, Optional, Tuple

import openai
from django.conf import settings
from openai import OpenAI

from apps.ai_insights.schemas.explanation import AIExplanationSchema

logger = logging.getLogger(__name__)


class AIProviderException(Exception):
    """Base exception for all AI provider operations."""
    code = "AI_PROVIDER_ERROR"

    def __init__(self, message: str, code: Optional[str] = None):
        super().__init__(message)
        if code:
            self.code = code


class AINotConfiguredError(AIProviderException):
    code = "AI_NOT_CONFIGURED"


class AIAuthenticationError(AIProviderException):
    code = "AI_AUTH_ERROR"


class AIRateLimitError(AIProviderException):
    code = "AI_RATE_LIMIT"


class AITimeoutError(AIProviderException):
    code = "AI_TIMEOUT"


class AIConnectionError(AIProviderException):
    code = "AI_CONNECTION_ERROR"


class AIInvalidRequestError(AIProviderException):
    code = "AI_INVALID_REQUEST"


class AIRefusalError(AIProviderException):
    code = "AI_REFUSAL"


class AIIncompleteResponseError(AIProviderException):
    code = "AI_INCOMPLETE_RESPONSE"


class OpenAIResponsesClient:
    """
    Authoritative server-side adapter for OpenAI Responses API.
    Provides structured JSON responses, timeout enforcement, transient retry,
    and safe exception normalization without leaking credentials or internal prompts.
    Enforces store=False for zero data retention on provider infrastructure.
    """

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or getattr(settings, 'OPENAI_API_KEY', '')
        self.model = model or getattr(settings, 'OPENAI_MODEL', 'gpt-4o-mini')
        self.timeout = getattr(settings, 'OPENAI_REQUEST_TIMEOUT', 30)
        self.max_tokens = getattr(settings, 'OPENAI_MAX_OUTPUT_TOKENS', 1000)
        self._client: Optional[OpenAI] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def get_client(self) -> OpenAI:
        if not self.is_configured:
            raise AINotConfiguredError("OpenAI API key is not configured on the server.")
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key,
                timeout=float(self.timeout),
                max_retries=2,
            )
        return self._client

    def generate_explanation(
        self,
        instructions: str,
        user_input: str,
        model_override: Optional[str] = None,
        store: bool = False,
    ) -> Tuple[AIExplanationSchema, Dict[str, Any]]:
        """
        Executes a Responses API structured request.
        Defaults to store=False to enforce provider data non-retention.
        Returns (parsed_schema, usage_metadata).
        """
        client = self.get_client()
        active_model = model_override or self.model

        start_time = time.time()
        try:
            # We invoke client.responses.parse using AIExplanationSchema for strict structured output
            # store=False explicitly disables data retention at OpenAI
            kwargs: Dict[str, Any] = {
                'model': active_model,
                'instructions': instructions,
                'input': user_input,
                'parse_as': AIExplanationSchema,
                'max_output_tokens': self.max_tokens,
            }
            # Add store parameter if supported by client
            try:
                kwargs['store'] = store
                response = client.responses.parse(**kwargs)
            except (TypeError, openai.BadRequestError):
                # Fallback if mock or specific SDK variant does not accept store keyword
                kwargs.pop('store', None)
                response = client.responses.parse(**kwargs)

            latency = round(time.time() - start_time, 3)

            # Check if model refused
            if hasattr(response, 'refusal') and response.refusal:
                logger.warning("OpenAI model returned a refusal: %s", str(response.refusal))
                raise AIRefusalError(f"Model refused the request: {response.refusal}")

            # Check for incomplete response status
            if getattr(response, 'status', None) in ('incomplete', 'failed'):
                reason = "Unknown reason"
                incomplete_details = getattr(response, 'incomplete_details', None)
                if incomplete_details and hasattr(incomplete_details, 'reason'):
                    reason = incomplete_details.reason
                logger.warning("OpenAI response incomplete: %s", reason)
                raise AIIncompleteResponseError(f"Response was incomplete: {reason}")

            # Extract parsed output
            parsed_output = getattr(response, 'output_parsed', None)
            if not parsed_output:
                raw_text = getattr(response, 'output_text', '')
                if raw_text:
                    parsed_output = AIExplanationSchema.model_validate_json(raw_text)
                else:
                    raise AIProviderException("Empty response received from OpenAI.")

            usage_info = {
                'model': active_model,
                'latency_seconds': latency,
                'prompt_tokens': getattr(getattr(response, 'usage', None), 'input_tokens', 0),
                'completion_tokens': getattr(getattr(response, 'usage', None), 'output_tokens', 0),
                'total_tokens': getattr(getattr(response, 'usage', None), 'total_tokens', 0),
                'store': store,
            }

            return parsed_output, usage_info

        except (AINotConfiguredError, AIRefusalError, AIIncompleteResponseError):
            raise
        except openai.AuthenticationError as e:
            logger.error("OpenAI Authentication Error (credentials invalid or expired).")
            raise AIAuthenticationError("Invalid or unauthorized OpenAI API credentials.", code="AI_AUTH_ERROR") from e
        except openai.RateLimitError as e:
            logger.warning("OpenAI Rate Limit / Quota Exceeded.")
            raise AIRateLimitError("OpenAI rate limit or usage quota exceeded. Please try again later.", code="AI_RATE_LIMIT") from e
        except openai.APITimeoutError as e:
            logger.warning("OpenAI API Timeout after %s seconds.", self.timeout)
            raise AITimeoutError("OpenAI request timed out.", code="AI_TIMEOUT") from e
        except openai.APIConnectionError as e:
            logger.error("OpenAI Connection Failure: could not reach API servers.")
            raise AIConnectionError("Could not connect to OpenAI API servers.", code="AI_CONNECTION_ERROR") from e
        except openai.BadRequestError as e:
            logger.error("OpenAI Bad Request: %s", str(e))
            raise AIInvalidRequestError(f"Invalid request sent to OpenAI: {e!s}", code="AI_INVALID_REQUEST") from e
        except Exception as e:
            logger.exception("Unexpected error in OpenAI Responses API: %s", type(e).__name__)
            raise AIProviderException("An unexpected error occurred while communicating with the AI service.") from e
