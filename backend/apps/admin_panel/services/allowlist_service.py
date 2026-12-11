"""Centralized, audited superuser-only service for Source B AdminEmailAllowlist mutations."""
from datetime import datetime
from typing import Iterable, Optional

from django.db import IntegrityError, transaction

from apps.admin_panel.models import AdminEmailAllowlist, allowlist_service_write_scope
from apps.admin_panel.services.audit_service import AdminAuditService
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
from apps.users.models import User


class AdminAllowlistService:
    """Enforces transactional, dual-authorized superuser governance over DB allowlist entries."""

    @staticmethod
    def _snapshot(entry: AdminEmailAllowlist) -> dict:
        return {
            'email': entry.normalized_email,
            'is_enabled': entry.is_enabled,
            'expires_at': entry.expires_at.isoformat() if entry.expires_at else None,
        }

    @classmethod
    def create_entry(
        cls,
        *,
        actor: User,
        email: str,
        is_enabled: bool = True,
        expires_at: Optional[datetime] = None,
        reason: str = '',
    ) -> AdminEmailAllowlist:
        with transaction.atomic(using='default'):
            locked_actor = User.objects.using('default').select_for_update().get(pk=actor.pk)
            AdminAuthorizationService.require_authorized_superuser(locked_actor)

            entry = AdminEmailAllowlist(
                email=email,
                is_enabled=bool(is_enabled),
                expires_at=expires_at,
                created_by=locked_actor,
                reason=str(reason or '').strip(),
            )
            with allowlist_service_write_scope():
                entry.save(using='default')
            AdminAuditService.log_action(
                actor=locked_actor,
                action='ADMIN_ALLOWLIST_ADDED',
                target_type='AdminEmailAllowlist',
                target_id=str(entry.id),
                changes={'after': cls._snapshot(entry)},
                reason=entry.reason or 'Allowlist entry created',
            )
            return entry

    @classmethod
    def update_entry(
        cls,
        *,
        actor: User,
        entry_id,
        is_enabled: Optional[bool] = None,
        expires_at: Optional[datetime] = None,
        clear_expiry: bool = False,
        reason: Optional[str] = None,
        email: Optional[str] = None,
    ) -> AdminEmailAllowlist:
        with transaction.atomic(using='default'):
            locked_actor = User.objects.using('default').select_for_update().get(pk=actor.pk)
            AdminAuthorizationService.require_authorized_superuser(locked_actor)

            entry = AdminEmailAllowlist.objects.using('default').select_for_update().get(pk=entry_id)
            before = cls._snapshot(entry)

            if email is not None:
                entry.email = email
            if is_enabled is not None:
                entry.is_enabled = bool(is_enabled)
            if clear_expiry:
                entry.expires_at = None
            elif expires_at is not None:
                entry.expires_at = expires_at
            if reason is not None:
                entry.reason = str(reason).strip()

            with allowlist_service_write_scope():
                entry.save(using='default')
            after = cls._snapshot(entry)
            if before != after or reason is not None:
                AdminAuditService.log_action(
                    actor=locked_actor,
                    action='ADMIN_ALLOWLIST_UPDATED',
                    target_type='AdminEmailAllowlist',
                    target_id=str(entry.id),
                    changes={'before': before, 'after': after},
                    reason=entry.reason or 'Allowlist entry updated',
                )
            return entry

    @classmethod
    def delete_entry(cls, *, actor: User, entry_id, reason: str = 'Removed via admin') -> str:
        with transaction.atomic(using='default'):
            locked_actor = User.objects.using('default').select_for_update().get(pk=actor.pk)
            AdminAuthorizationService.require_authorized_superuser(locked_actor)

            entry = AdminEmailAllowlist.objects.using('default').select_for_update().get(pk=entry_id)
            target_id = str(entry.id)
            before = cls._snapshot(entry)
            with allowlist_service_write_scope():
                entry.delete(using='default')
            AdminAuditService.log_action(
                actor=locked_actor,
                action='ADMIN_ALLOWLIST_REMOVED',
                target_type='AdminEmailAllowlist',
                target_id=target_id,
                changes={'before': before},
                reason=reason,
            )
            return target_id

    @classmethod
    def bulk_delete_entries(
        cls,
        *,
        actor: User,
        entries: Iterable[AdminEmailAllowlist],
        reason: str = 'Bulk removed via Django Admin',
    ) -> int:
        entry_ids = [e.pk for e in entries]
        if not entry_ids:
            return 0

        with transaction.atomic(using='default'):
            locked_actor = User.objects.using('default').select_for_update().get(pk=actor.pk)
            AdminAuthorizationService.require_authorized_superuser(locked_actor)

            locked_entries = list(
                AdminEmailAllowlist.objects.using('default')
                .select_for_update()
                .filter(pk__in=entry_ids)
                .order_by('id')
            )
            for entry in locked_entries:
                target_id = str(entry.id)
                before = cls._snapshot(entry)
                with allowlist_service_write_scope():
                    entry.delete(using='default')
                AdminAuditService.log_action(
                    actor=locked_actor,
                    action='ADMIN_ALLOWLIST_REMOVED',
                    target_type='AdminEmailAllowlist',
                    target_id=target_id,
                    changes={'before': before},
                    reason=reason,
                )
            return len(locked_entries)

    @classmethod
    def bootstrap_entry(
        cls,
        *,
        email: str,
        enable: Optional[bool] = None,
        expires_at: Optional[datetime] = None,
        clear_expiry: bool = False,
        reason: Optional[str] = None,
    ) -> tuple[AdminEmailAllowlist, str]:
        """
        Concurrency-safe, idempotent CLI bootstrap for Source B allowlist entries.
        For existing entries, preserves `is_enabled`, `expires_at`, and `reason` unless
        explicitly requested by the operator.
        """
        normalized = AdminEmailAllowlist.normalize_email_value(email)

        for attempt in range(2):
            try:
                with transaction.atomic(using='default'):
                    existing = (
                        AdminEmailAllowlist.objects.using('default')
                        .select_for_update()
                        .filter(normalized_email=normalized)
                        .first()
                    )
                    if existing is None:
                        initial_enabled = True if enable is None else bool(enable)
                        initial_reason = (reason or 'Bootstrap administrator allowlist entry.').strip()
                        with allowlist_service_write_scope():
                            entry = AdminEmailAllowlist.objects.using('default').create(
                                email=normalized,
                                is_enabled=initial_enabled,
                                expires_at=None if clear_expiry else expires_at,
                                reason=initial_reason,
                            )
                        AdminAuditService.log_system_action(
                            action='ADMIN_ALLOWLIST_BOOTSTRAPPED',
                            target_type='AdminEmailAllowlist',
                            target_id=str(entry.id),
                            changes={'after': cls._snapshot(entry)},
                            reason=initial_reason,
                        )
                        return entry, 'created'

                    before = cls._snapshot(existing)
                    changed = False
                    if enable is not None and existing.is_enabled != bool(enable):
                        existing.is_enabled = bool(enable)
                        changed = True
                    if clear_expiry and existing.expires_at is not None:
                        existing.expires_at = None
                        changed = True
                    elif expires_at is not None and existing.expires_at != expires_at:
                        existing.expires_at = expires_at
                        changed = True
                    if reason is not None and existing.reason != reason.strip():
                        existing.reason = reason.strip()
                        changed = True

                    if changed:
                        with allowlist_service_write_scope():
                            existing.save(using='default')
                        AdminAuditService.log_system_action(
                            action='ADMIN_ALLOWLIST_BOOTSTRAP_UPDATED',
                            target_type='AdminEmailAllowlist',
                            target_id=str(existing.id),
                            changes={'before': before, 'after': cls._snapshot(existing)},
                            reason=existing.reason or 'Bootstrap update',
                        )
                        return existing, 'updated'
                    return existing, 'unchanged'
            except IntegrityError:
                if attempt == 0:
                    continue
                raise
        raise RuntimeError('Unreachable bootstrap state.')
