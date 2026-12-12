"""Tests for AdminAuditLog immutability, sensitive-data exclusion, and DB routing."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings

from apps.admin_panel.models import MAX_AUDIT_REASON_LENGTH, AdminAuditLog, AdminEmailAllowlist
from apps.admin_panel.services import AdminAuditService
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.portfolios.models import Portfolio
from apps.users.models import User
from config.database.registry import get_model_owner


@override_settings(ADMIN_ALLOWED_EMAILS='audit.staff@example.com')
class AdminAuditLogTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.staff = User.objects.create_user(
            email='audit.staff@example.com',
            password='ValidPassword123!',
            full_name='Audit Staff',
            is_staff=True,
        )
        self.staff_allow, _ = AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)
        self.customer = User.objects.create_user(
            email='audit.customer@example.com',
            password='ValidPassword123!',
            full_name='Audit Customer',
            is_staff=False,
        )

    def test_log_action_persists_entry_and_scrubs_sensitive_fields(self):
        entry = AdminAuditService.log_action(
            actor=self.staff,
            action='USER_INSPECTED',
            target_type='User',
            target_id=self.customer.id,
            changes={
                'is_active': {'before': True, 'after': False},
                'password': 'secret-value',
                'password_hash': 'pbkdf2_sha256$...',
                'nested': {
                    'reset_token': 'tok-123',
                    'csrfToken': 'csrf-xyz',
                    'sessionid': 'sess-999',
                    'database_url': 'postgres://bad',
                    'allowed_note': 'sanitized-ok',
                },
            },
            reason='Security review test',
        )
        self.assertIsNotNone(entry.id)
        self.assertEqual(entry.actor_id, self.staff.id)
        self.assertEqual(entry.actor_type, AdminAuditLog.ActorType.ADMIN)
        self.assertIsNotNone(entry.created_at.tzinfo)
        self.assertEqual(entry.changes['is_active'], {'before': True, 'after': False})
        self.assertNotIn('password', entry.changes)
        self.assertNotIn('password_hash', entry.changes)
        self.assertNotIn('reset_token', entry.changes['nested'])
        self.assertNotIn('csrfToken', entry.changes['nested'])
        self.assertNotIn('sessionid', entry.changes['nested'])
        self.assertNotIn('database_url', entry.changes['nested'])
        self.assertEqual(entry.changes['nested']['allowed_note'], 'sanitized-ok')

    def test_missing_or_non_staff_actor_rejected_for_admin_audit_entries(self):
        with self.assertRaises(PermissionDenied):
            AdminAuditService.log_action(
                actor=None,
                action='INVALID',
                target_type='User',
                target_id='123',
            )

        with self.assertRaises(PermissionDenied):
            AdminAuditService.log_action(
                actor=self.customer,
                action='INVALID',
                target_type='User',
                target_id='123',
            )

    def test_system_audit_action_distinguished_from_admin_actor(self):
        entry = AdminAuditService.log_system_action(
            action='SYSTEM_CHECK',
            target_type='System',
            target_id='audit-health',
            reason='Internal job verification',
        )
        self.assertIsNone(entry.actor_id)
        self.assertEqual(entry.actor_type, AdminAuditLog.ActorType.SYSTEM)

    def test_audit_log_is_immutable_and_undeletable(self):
        entry = AdminAuditService.log_action(
            actor=self.staff,
            action='PORTFOLIO_REVIEWED',
            target_type='Portfolio',
            target_id='abc-123',
            reason='Initial check',
        )

        entry.reason = 'Tampered reason'
        with self.assertRaises(ValidationError):
            entry.save()

        with self.assertRaises(ValidationError):
            entry.delete()

        with self.assertRaises(ValidationError):
            AdminAuditLog.objects.filter(pk=entry.pk).update(reason='Bulk tamper')

        with self.assertRaises(ValidationError):
            AdminAuditLog.objects.filter(pk=entry.pk).delete()

        # Verify original intact
        refreshed = AdminAuditLog.objects.get(pk=entry.pk)
        self.assertEqual(refreshed.reason, 'Initial check')

    def test_audit_log_routes_strictly_to_operational_database_and_survives_target_delete(self):
        self.assertEqual(get_model_owner('admin_panel', 'adminauditlog'), 'default')

        portfolio = Portfolio.objects.create(user=self.customer, name='Temp Portfolio')
        pid = str(portfolio.id)
        entry = AdminAuditService.log_action(
            actor=self.staff,
            action='PORTFOLIO_FLAGGED',
            target_type='Portfolio',
            target_id=pid,
        )
        portfolio.delete()
        self.assertTrue(AdminAuditLog.objects.using('default').filter(pk=entry.pk, target_id=pid).exists())

        bad_entry = AdminAuditLog(
            actor=self.staff,
            actor_type=AdminAuditLog.ActorType.ADMIN,
            action='WRONG_DB',
            target_type='Portfolio',
            target_id=pid,
        )
        with self.assertRaises(ValidationError):
            bad_entry.save(using='market_data')

    def test_audit_hardening_redacts_secrets_blocks_bulk_mutation_and_unlisted_actors(self):
        # Free-text credential pattern scrubbing and list sanitization
        entry = AdminAuditService.log_action(
            actor=self.staff,
            action='SECURITY_CHECK',
            target_type='User',
            target_id=self.customer.id,
            changes={'notes': ['ok', 'Bearer super-secret-token-value', {'apiKey': 'should-remove'}]},
            reason='Investigated postgresql://user:pass@db.example/prod and sk-abcdef1234567890',
        )
        self.assertIn('[REDACTED]', entry.reason)
        self.assertNotIn('user:pass@', entry.reason)
        self.assertNotIn('sk-abcdef1234567890', entry.reason)
        self.assertEqual(entry.changes['notes'][1], '[REDACTED]')
        self.assertNotIn('apiKey', entry.changes['notes'][2])

        # Bulk operations blocked on AdminAuditLog
        with self.assertRaises(ValidationError):
            AdminAuditLog.objects.bulk_create([
                AdminAuditLog(
                    actor=self.staff,
                    actor_type=AdminAuditLog.ActorType.ADMIN,
                    action='BYPASS',
                    target_type='User',
                    target_id=str(self.customer.id),
                )
            ])
        with self.assertRaises(ValidationError):
            AdminAuditLog.objects.bulk_update([entry], ['reason'])

        # Direct oversized reason rejected
        long_reason_log = AdminAuditLog(
            actor=self.staff,
            actor_type=AdminAuditLog.ActorType.ADMIN,
            action='LONG_REASON',
            target_type='User',
            target_id=str(self.customer.id),
            reason='x' * (MAX_AUDIT_REASON_LENGTH + 5),
        )
        with self.assertRaises(ValidationError):
            long_reason_log.full_clean()

        # Staff without dual allowlist cannot write admin audit records
        unlisted_staff = User.objects.create_user(
            email='unlisted.staff@example.com',
            password='ValidPassword123!',
            full_name='Unlisted Staff',
            is_staff=True,
        )
        with self.assertRaises(PermissionDenied):
            AdminAuditService.log_action(
                actor=unlisted_staff,
                action='BYPASS_CHECK',
                target_type='User',
                target_id=str(self.customer.id),
            )
        with self.assertRaises(PermissionDenied):
            AdminAuditService.log_read_access(
                actor=unlisted_staff,
                action='READ_CHECK',
                target_type='User',
                target_id=str(self.customer.id),
            )

    def test_direct_audit_and_allowlist_writes_blocked_outside_services(self):
        with self.assertRaises(ValidationError):
            AdminAuditLog.objects.create(
                actor=self.staff,
                actor_type=AdminAuditLog.ActorType.ADMIN,
                action='PORTFOLIO_REVIEWED',
                target_type='User',
                target_id=str(self.customer.id),
            )
        with self.assertRaises(ValidationError):
            AdminAuditLog(
                actor=self.staff,
                actor_type=AdminAuditLog.ActorType.ADMIN,
                action='PORTFOLIO_REVIEWED',
                target_type='User',
                target_id=str(self.customer.id),
            ).save()
        with self.assertRaises(ValidationError):
            AdminEmailAllowlist.objects.create(email='bypass@example.com', is_enabled=True)
        with self.assertRaises(ValidationError):
            self.staff_allow.is_enabled = False
            self.staff_allow.save()
        with self.assertRaises(ValidationError):
            self.staff_allow.delete()
