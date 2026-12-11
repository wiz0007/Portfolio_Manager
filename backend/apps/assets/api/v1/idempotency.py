"""Shared HTTP idempotency key validation, canonical payload hashing, and rollback sentinel."""
import hashlib
import json
from typing import Any, Dict, Optional

from rest_framework import serializers as drf_serializers


class IdempotencyRaceException(Exception):
    """Internal control-flow exception forcing full transaction rollback on unique-key race."""

    def __init__(self, idem_key: str, req_hash: str):
        self.idem_key = idem_key
        self.req_hash = req_hash
        super().__init__('Concurrent idempotency key conflict')


def extract_valid_idempotency_key(request) -> Optional[str]:
    raw_key = None
    if 'Idempotency-Key' in request.headers:
        raw_key = request.headers.get('Idempotency-Key')
    elif 'X-Idempotency-Key' in request.headers:
        raw_key = request.headers.get('X-Idempotency-Key')
    elif 'HTTP_IDEMPOTENCY_KEY' in request.META:
        raw_key = request.META.get('HTTP_IDEMPOTENCY_KEY')
    elif 'HTTP_X_IDEMPOTENCY_KEY' in request.META:
        raw_key = request.META.get('HTTP_X_IDEMPOTENCY_KEY')

    if raw_key is None:
        return None
    if not isinstance(raw_key, str):
        raise drf_serializers.ValidationError({'idempotency_key': 'Invalid Idempotency-Key header.'})
    cleaned = raw_key.strip()
    if not cleaned:
        raise drf_serializers.ValidationError({'idempotency_key': 'Idempotency-Key header cannot be blank.'})
    if len(cleaned) > 255:
        raise drf_serializers.ValidationError({'idempotency_key': 'Idempotency-Key cannot exceed 255 characters.'})
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise drf_serializers.ValidationError({'idempotency_key': 'Idempotency-Key contains invalid control characters.'})
    return cleaned


def compute_canonical_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()
