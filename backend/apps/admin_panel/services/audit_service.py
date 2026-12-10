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
    'demo_mode',
    'reporting_currency',
    'has_date_range',
})

MAX_AUDIT_FIELD_STRING_LENGTH = 500

_MUTATION_ACTION_SCHEMAS = {
    'USER_ACTIVATED': {
        'allowed_keys': frozenset({'is_active'}),
        'nested_keys': frozenset({'before', 'after'}),
        'reason_required': True,
    },
    'USER_DEACTIVATED': {
        'allowed_keys': frozenset({'is_active'}),
        'nested_keys': frozenset({'before', 'after'}),
        'reason_required': True,
    },
    'PORTFOLIO_ARCHIVED': {
        'allowed_keys': frozenset({'is_archived'}),
        'nested_keys': frozenset({'before', 'after'}),
        'reason_required': True,
    },
    'PORTFOLIO_RESTORED': {
        'allowed_keys': frozenset({'is_archived'}),
        'nested_keys': frozenset({'before', 'after'}),
        'reason_required': True,
    },
    'INVESTMENT_CLOSED': {
        'allowed_keys': frozenset({'before', 'after'}),
        'nested_keys': frozenset({'is_active', 'closed_date', 'closure_reason', 'is_visible'}),
        'reason_required': True,
    },
    'INVESTMENT_REOPENED': {
        'allowed_keys': frozenset({'before', 'after'}),
        'nested_keys': frozenset({'is_active', 'closed_date', 'closure_reason', 'is_visible'}),
        'reason_required': True,
    },
    'INVESTMENT_HIDDEN': {
        'allowed_keys': frozenset({'before', 'after'}),
        'nested_keys': frozenset({'is_visible', 'is_active'}),
        'reason_required': True,
    },
    'INVESTMENT_VISIBILITY_RESTORED': {
        'allowed_keys': frozenset({'before', 'after'}),
        'nested_keys': frozenset({'is_visible', 'is_active'}),
        'reason_required': True,
    },
    'ADMIN_ALLOWLIST_ADDED': {
        'allowed_keys': frozenset({'before', 'after', 'snapshot'}),
        'nested_keys': frozenset({'email', 'is_enabled', 'expires_at'}),
        'reason_required': False,
    },
    'ADMIN_ALLOWLIST_UPDATED': {
        'allowed_keys': frozenset({'before', 'after'}),
        'nested_keys': frozenset({'email', 'is_enabled', 'expires_at'}),
        'reason_required': False,
    },
    'ADMIN_ALLOWLIST_REMOVED': {
        'allowed_keys': frozenset({'before'}),
        'nested_keys': frozenset({'email', 'is_enabled', 'expires_at'}),
        'reason_required': False,
    },
    'ADMIN_ALLOWLIST_BOOTSTRAPPED': {
        'allowed_keys': frozenset({'after'}),
        'nested_keys': frozenset({'email', 'is_enabled', 'expires_at'}),
        'reason_required': False,
    },
    'ADMIN_ALLOWLIST_BOOTSTRAP_UPDATED': {
        'allowed_keys': frozenset({'before', 'after'}),
        'nested_keys': frozenset({'email', 'is_enabled', 'expires_at'}),
        'reason_required': False,
    },
    # Explicit operational test & inspection schemas (strictly disallowing arbitrary unknown actions)
    'USER_INSPECTED': {
        'allowed_keys': frozenset({'is_active', 'nested'}),
        'nested_keys': frozenset({'before', 'after', 'allowed_note'}),
        'reason_required': False,
    },
    'PORTFOLIO_REVIEWED': {
        'allowed_keys': frozenset(),
        'nested_keys': frozenset(),
        'reason_required': False,
    },
    'PORTFOLIO_FLAGGED': {
        'allowed_keys': frozenset(),
        'nested_keys': frozenset(),
        'reason_required': False,
    },
    'SECURITY_CHECK': {
        'allowed_keys': frozenset({'notes'}),
        'nested_keys': frozenset(),
        'reason_required': False,
        'allow_list_top_key': 'notes',
    },
    'SYSTEM_CHECK': {
        'allowed_keys': frozenset(),
        'nested_keys': frozenset(),
        'reason_required': False,
    },
}


def _validate_scalar_value(val: Any) -> Any:
    if val is None or isinstance(val, bool) or isinstance(val, int) or isinstance(val, float):
        return val
    if isinstance(val, str):
        if len(val) > MAX_AUDIT_FIELD_STRING_LENGTH:
            raise ValidationError({'changes': f'Audit metadata string cannot exceed {MAX_AUDIT_FIELD_STRING_LENGTH} characters.'})
        return val
    raise ValidationError({'changes': 'Unsupported metadata value type inside audit record.'})


def validate_mutation_audit_metadata(action: str, sanitized_changes: Any, clean_reason: str) -> Dict[str, Any]:
    action_key = str(action or '').strip()
    schema = _MUTATION_ACTION_SCHEMAS.get(action_key)
    if schema is None:
        raise ValidationError({'action': f"Unsupported audit action '{action_key}'."})

    if schema.get('reason_required') and not clean_reason:
        raise ValidationError({'reason': f"An administrative reason is required for action '{action_key}'."})

    if not isinstance(sanitized_changes, dict):
        raise ValidationError({'changes': 'Audit changes payload must be a JSON object.'})

    allowed_keys = schema['allowed_keys']
    nested_keys = schema['nested_keys']
    validated: Dict[str, Any] = {}

    for key, val in sanitized_changes.items():
        if key not in allowed_keys:
            raise ValidationError({'changes': f"Unexpected audit metadata field '{key}' for action '{action_key}'."})
        if isinstance(val, dict):
            nested_out: Dict[str, Any] = {}
            for n_key, n_val in val.items():
                if n_key not in nested_keys:
                    raise ValidationError({'changes': f"Unexpected nested audit field '{n_key}' for action '{action_key}'."})
                nested_out[n_key] = _validate_scalar_value(n_val)
            validated[key] = nested_out
        elif isinstance(val, list):
            if schema.get('allow_list_top_key') != key:
                raise ValidationError({'changes': f"Unexpected list metadata field '{key}' for action '{action_key}'."})
            validated[key] = val
        else:
            if key in ('before', 'after', 'snapshot'):
                raise ValidationError({'changes': f"Audit field '{key}' must be a JSON object."})
            validated[key] = _validate_scalar_value(val)

    return validated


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
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        validated_changes = validate_mutation_audit_metadata(action, sanitized_changes, clean_reason)

        with transaction.atomic(using='default'):
            entry = AdminAuditLog(
                actor=actor,
                actor_type=AdminAuditLog.ActorType.ADMIN,
                action=str(action).strip(),
                target_type=str(target_type).strip(),
                target_id=str(target_id).strip(),
                changes=validated_changes,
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
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        validated_changes = validate_mutation_audit_metadata(action, sanitized_changes, clean_reason)

        with transaction.atomic(using='default'):
            entry = AdminAuditLog(
                actor=None,
                actor_type=AdminAuditLog.ActorType.SYSTEM,
                action=str(action).strip(),
                target_type=str(target_type).strip(),
                target_id=str(target_id).strip(),
                changes=validated_changes,
                reason=clean_reason,
                created_at=timezone.now(),
            )
            entry.save(using='default')
            return entry
