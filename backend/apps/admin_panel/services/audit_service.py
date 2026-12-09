"""Centralized administrative audit logging service with sensitive-data scrubbing."""
import re
from typing import Any, Dict, Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.admin_panel.models import MAX_AUDIT_REASON_LENGTH, AdminAuditLog
from apps.admin_panel.services.authorization_service import AdminAuthorizationService

_SENSITIVE_KEY_TOKENS = (
    'password',
    'passwd',
    'secret',
    'token',
    'csrf',
    'session',
    'cookie',
    'authorization',
    'api_key',
    'apikey',
    'database_url',
    'credential',
    'private_key',
)

_CREDENTIAL_VALUE_PATTERNS = (
    re.compile(r'pbkdf2_sha256\$\S+', re.IGNORECASE),
    re.compile(r'argon2\$\S+', re.IGNORECASE),
    re.compile(r'\$2[aby]\$\S+', re.IGNORECASE),
    re.compile(r'(?:postgres(?:ql)?|rediss?)://\S+', re.IGNORECASE),
    re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/=]+', re.IGNORECASE),
    re.compile(r'\bsk-[A-Za-z0-9_\-]{12,}\b'),
    re.compile(r'(?:sessionid|csrftoken|password|secret|token|api_key)\s*[:=]\s*[^\s,;]+', re.IGNORECASE),
)


_ALLOWED_READ_METADATA_KEYS = frozenset({
    'surface',
    'page',
    'page_size',
    'has_search',
    'result_count',
    'filter_count',
    'ordering',
    'category',
})


def _is_sensitive_key(key: Any) -> bool:
    key_norm = str(key).lower().replace('-', '_')
    return any(tok in key_norm for tok in _SENSITIVE_KEY_TOKENS)


def sanitize_text_value(text: Optional[str], max_length: Optional[int] = None) -> str:
    """Redact credential-like patterns from free-text strings without corrupting normal notes."""
    if not text:
        return ''
    cleaned = str(text).strip()
    for pattern in _CREDENTIAL_VALUE_PATTERNS:
        cleaned = pattern.sub('[REDACTED]', cleaned)
    if max_length is not None and len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned


def sanitize_audit_payload(value: Any) -> Any:
    """Recursively remove sensitive keys and redact credential-like string values."""
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in value.items():
            if _is_sensitive_key(k):
                continue
            cleaned[str(k)] = sanitize_audit_payload(v)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [sanitize_audit_payload(item) for item in value]
    if isinstance(value, str):
        return sanitize_text_value(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return sanitize_text_value(str(value))


class AdminAuditService:
    """
    Central entry point for creating immutable administrative mutation and read-access
    audit records strictly on the operational ('default') database.
    """

    @classmethod
    def log_action(
        cls,
        *,
        actor,
        action: str,
        target_type: str,
        target_id: Any,
        changes: Optional[Dict[str, Any]] = None,
        reason: str = '',
    ) -> AdminAuditLog:
        """Record an action initiated by a currently authorized administrator."""
        AdminAuthorizationService.require_authorized_admin(actor)

        sanitized_changes = sanitize_audit_payload(changes or {})
        if not isinstance(sanitized_changes, dict):
            raise ValidationError({'changes': 'Audit changes payload must be a JSON object.'})

        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)

        with transaction.atomic(using='default'):
            entry = AdminAuditLog(
                actor=actor,
                actor_type=AdminAuditLog.ActorType.ADMIN,
                action=str(action).strip(),
                target_type=str(target_type).strip(),
                target_id=str(target_id).strip(),
                changes=sanitized_changes,
                reason=clean_reason,
                created_at=timezone.now(),
            )
            entry.save(using='default')
            return entry

    @classmethod
    def log_read_access(
        cls,
        *,
        actor,
        action: str,
        target_type: str,
        target_id: Any = 'COLLECTION',
        surface: str = 'REACT_API',
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AdminAuditLog:
        """
        Fail-closed read-access audit entry for sensitive administrative inspections.
        Excludes customer financial values and raw search queries.
        """
        AdminAuthorizationService.require_authorized_admin(actor)
        safe_meta = sanitize_audit_payload(metadata or {})
        if not isinstance(safe_meta, dict):
            safe_meta = {}
        allowlisted_meta = {
            k: v for k, v in safe_meta.items() if k in _ALLOWED_READ_METADATA_KEYS
        }
        payload = {'surface': str(surface).strip(), **allowlisted_meta}

        with transaction.atomic(using='default'):
            entry = AdminAuditLog(
                actor=actor,
                actor_type=AdminAuditLog.ActorType.ADMIN,
                action=str(action).strip(),
                target_type=str(target_type).strip(),
                target_id=str(target_id).strip(),
                changes=payload,
                reason='Administrative read inspection',
                created_at=timezone.now(),
            )
            entry.save(using='default')
            return entry

    @classmethod
    def log_system_action(
        cls,
        *,
        action: str,
        target_type: str,
        target_id: Any,
        changes: Optional[Dict[str, Any]] = None,
        reason: str = '',
    ) -> AdminAuditLog:
        """Record an internal system operation clearly distinct from admin actor actions."""
        sanitized_changes = sanitize_audit_payload(changes or {})
        if not isinstance(sanitized_changes, dict):
            raise ValidationError({'changes': 'Audit changes payload must be a JSON object.'})

        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)

        with transaction.atomic(using='default'):
            entry = AdminAuditLog(
                actor=None,
                actor_type=AdminAuditLog.ActorType.SYSTEM,
                action=str(action).strip(),
                target_type=str(target_type).strip(),
                target_id=str(target_id).strip(),
                changes=sanitized_changes,
                reason=clean_reason,
                created_at=timezone.now(),
            )
            entry.save(using='default')
            return entry
