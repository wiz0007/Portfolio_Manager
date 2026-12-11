"""Backend tests for dual-source administrative authorization and /api/v1/admin/me/."""
from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import AdminAuditLog, AdminEmailAllowlist
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
from apps.users.models import User


@override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com, super@example.com')
class AdminPermissionAndApiTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.password = 'ValidAdminPass123!'
        self.customer = User.objects.create_user(
            email='customer@example.com',
            password=self.password,
            full_name='Ordinary Customer',
            is_staff=False,
            is_superuser=False,
            is_active=True,
        )
        self.staff_user = User.objects.create_user(
            email='staff@example.com',
            password=self.password,
            full_name='Staff Admin',
            is_staff=True,
            is_superuser=False,
            is_active=True,
        )
        self.superuser = User.objects.create_superuser(
            email='super@example.com',
            password=self.password,
            full_name='Super Admin',
        )
        self.inactive_staff = User.objects.create_user(
            email='inactive.staff@example.com',
            password=self.password,
            full_name='Inactive Staff',
            is_staff=True,
            is_superuser=False,
            is_active=False,
        )
        self.inactive_superuser = User.objects.create_superuser(
            email='inactive.super@example.com',
            password=self.password,
            full_name='Inactive Super',
            is_active=False,
        )
        self.staff_allowlist, _ = AdminAllowlistService.bootstrap_entry(
            email='staff@example.com',
            enable=True,
            reason='Sprint 2 staff test entry',
        )
        self.super_allowlist, _ = AdminAllowlistService.bootstrap_entry(
            email='super@example.com',
            enable=True,
            reason='Sprint 2 superuser test entry',
        )

    def test_anonymous_user_receives_401(self):
        client = APIClient()
        resp = client.get('/api/v1/admin/me/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_non_staff_customer_receives_403_even_if_allowlisted(self):
        AdminAllowlistService.bootstrap_entry(email=self.customer.email, enable=True)
        client = APIClient()
        client.force_authenticate(user=self.customer)
        with override_settings(ADMIN_ALLOWED_EMAILS='customer@example.com'):
            resp = client.get(
                '/api/v1/admin/me/?is_staff=true&is_superuser=true',
                HTTP_X_IS_STAFF='true',
            )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertNotIn('permissions', resp.data)
        self.assertNotIn('is_staff', resp.data)

    def test_inactive_staff_and_inactive_superuser_denied_even_if_dual_allowlisted(self):
        AdminAllowlistService.bootstrap_entry(email=self.inactive_staff.email, enable=True)
        AdminAllowlistService.bootstrap_entry(email=self.inactive_superuser.email, enable=True)
        client = APIClient()
        with override_settings(ADMIN_ALLOWED_EMAILS='inactive.staff@example.com,inactive.super@example.com'):
            client.force_authenticate(user=self.inactive_staff)
            resp = client.get('/api/v1/admin/me/')
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

            client.force_authenticate(user=self.inactive_superuser)
            resp_super = client.get('/api/v1/admin/me/')
            self.assertEqual(resp_super.status_code, status.HTTP_403_FORBIDDEN)

    def test_dual_source_matrix_env_only_db_only_and_missing(self):
        client = APIClient()
        client.force_authenticate(user=self.staff_user)

        # Both present -> 200
        self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_200_OK)

        # ENV missing -> fail closed (403)
        with override_settings(ADMIN_ALLOWED_EMAILS=''):
            self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

        # Only ENV present, DB missing/disabled -> 403
        AdminAllowlistService.bootstrap_entry(email=self.staff_user.email, enable=False)
        self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

        # Only DB present, ENV missing -> 403
        AdminAllowlistService.bootstrap_entry(email=self.staff_user.email, enable=True)
        with override_settings(ADMIN_ALLOWED_EMAILS='other@example.com'):
            self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

        # Expired DB entry -> 403
        AdminAllowlistService.bootstrap_entry(
            email=self.staff_user.email,
            enable=True,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

        # DB allowlist deleted mid-session -> 403
        AdminAllowlistService.delete_entry(
            actor=self.superuser,
            entry_id=self.staff_allowlist.id,
            reason='Test revocation deletion',
        )
        self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

    def test_env_parser_handles_casing_whitespace_duplicates_wildcards_and_malformed(self):
        parsed = AdminAuthorizationService.parse_allowed_emails(
            '  Staff@EXAMPLE.com , staff@example.com, *@example.com, @example.com, bad-email, Super@Example.COM  '
        )
        self.assertEqual(parsed, frozenset({'staff@example.com', 'super@example.com'}))
        self.assertEqual(AdminAuthorizationService.parse_allowed_emails(None), frozenset())
        self.assertEqual(AdminAuthorizationService.parse_allowed_emails(''), frozenset())

    def test_database_outage_fails_closed(self):
        client = APIClient()
        client.force_authenticate(user=self.superuser)
        with patch.object(AdminEmailAllowlist.objects, 'using', side_effect=DatabaseError('DB down')):
            resp = client.get('/api/v1/admin/me/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_user_email_change_requires_new_email_in_both_sources(self):
        client = APIClient()
        client.force_authenticate(user=self.staff_user)
        self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_200_OK)

        self.staff_user.email = 'new.staff@example.com'
        self.staff_user.save(update_fields=['email'])
        self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

    def test_active_staff_authorized_with_minimal_safe_payload(self):
        client = APIClient()
        client.force_authenticate(user=self.staff_user)
        resp = client.get('/api/v1/admin/me/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(resp.data.keys()),
            {'id', 'full_name', 'email', 'is_staff', 'is_superuser', 'is_active', 'is_email_verified', 'permissions'},
        )
        self.assertTrue(resp.data['is_staff'])
        self.assertFalse(resp.data['is_superuser'])
        self.assertTrue(resp.data['permissions']['can_access_admin_panel'])
        self.assertFalse(resp.data['permissions']['can_manage_groups_and_permissions'])
        self.assertNotIn('password', resp.data)
        self.assertNotIn('sessionid', str(resp.data).lower())

    def test_active_superuser_authorized_only_when_dual_allowlisted(self):
        client = APIClient()
        client.force_authenticate(user=self.superuser)
        resp = client.get('/api/v1/admin/me/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data['is_superuser'])
        self.assertTrue(resp.data['permissions']['can_manage_groups_and_permissions'])

        # Remove superuser from ENV -> denied even though is_superuser=True
        with override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com'):
            self.assertEqual(client.get('/api/v1/admin/me/').status_code, status.HTTP_403_FORBIDDEN)

    def test_unverified_staff_respects_email_verification_policy(self):
        client = APIClient()
        client.force_authenticate(user=self.staff_user)

        with override_settings(REQUIRE_VERIFIED_EMAIL_FOR_API=False):
            resp_dev = client.get('/api/v1/admin/me/')
            self.assertEqual(resp_dev.status_code, status.HTTP_200_OK)

        with override_settings(REQUIRE_VERIFIED_EMAIL_FOR_API=True):
            resp_prod = client.get('/api/v1/admin/me/')
            self.assertEqual(resp_prod.status_code, status.HTTP_403_FORBIDDEN)

    def test_bootstrap_admin_allowlist_command_idempotent_and_safe(self):
        call_command('bootstrap_admin_allowlist', email='BootStrap@Example.COM', reason='Initial setup')
        entry = AdminEmailAllowlist.objects.get(normalized_email='bootstrap@example.com')
        self.assertTrue(entry.is_enabled)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                target_type='AdminEmailAllowlist',
                target_id=str(entry.id),
                actor_type=AdminAuditLog.ActorType.SYSTEM,
            ).exists()
        )
        # Re-running is idempotent and does not raise or duplicate
        call_command('bootstrap_admin_allowlist', email='bootstrap@example.com', reason='Initial setup')
        self.assertEqual(AdminEmailAllowlist.objects.filter(normalized_email='bootstrap@example.com').count(), 1)

        with self.assertRaises(CommandError):
            call_command('bootstrap_admin_allowlist', email='*@example.com')

    def test_real_session_login_and_logout_lifecycle(self):
        client = APIClient()
        login_resp = client.post(
            '/api/v1/auth/login/',
            {'email': self.staff_user.email, 'password': self.password},
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        me_resp = client.get('/api/v1/admin/me/')
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data['email'], self.staff_user.email)

        client.post('/api/v1/auth/logout/')
        after_logout = client.get('/api/v1/admin/me/')
        self.assertEqual(after_logout.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_generic_denial_message_and_no_store_cache_headers(self):
        client = APIClient()
        client.force_authenticate(user=self.customer)
        resp_denied = client.get('/api/v1/admin/me/')
        self.assertEqual(resp_denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp_denied.data['detail'], 'Administrator access is not permitted.')
        self.assertEqual(resp_denied['Cache-Control'], 'private, no-store')
        self.assertEqual(resp_denied['Pragma'], 'no-cache')

        # Active staff missing DB allowlist gets the exact same external message (no reason_code leak)
        AdminAllowlistService.bootstrap_entry(email=self.staff_user.email, enable=False)
        client.force_authenticate(user=self.staff_user)
        resp_db_denied = client.get('/api/v1/admin/me/')
        self.assertEqual(resp_db_denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp_db_denied.data['detail'], 'Administrator access is not permitted.')
        self.assertNotIn('DB_ALLOWLIST_DENIED', str(resp_db_denied.data))

        # Re-enable and check authorized response also carries no-store headers
        AdminAllowlistService.bootstrap_entry(email=self.staff_user.email, enable=True)
        resp_ok = client.get('/api/v1/admin/me/')
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_ok['Cache-Control'], 'private, no-store')
        self.assertEqual(resp_ok['Pragma'], 'no-cache')

    def test_bootstrap_preserves_disabled_state_unless_explicitly_changed(self):
        call_command(
            'bootstrap_admin_allowlist',
            email='revoked.admin@example.com',
            disable=True,
            reason='Suspended pending review',
        )
        entry = AdminEmailAllowlist.objects.get(normalized_email='revoked.admin@example.com')
        self.assertFalse(entry.is_enabled)

        # Re-running bootstrap without --enable must NOT accidentally re-enable
        call_command('bootstrap_admin_allowlist', email='revoked.admin@example.com')
        entry.refresh_from_db()
        self.assertFalse(entry.is_enabled)

        # Explicit --enable re-enables and records audit
        call_command('bootstrap_admin_allowlist', email='revoked.admin@example.com', enable=True)
        entry.refresh_from_db()
        self.assertTrue(entry.is_enabled)
