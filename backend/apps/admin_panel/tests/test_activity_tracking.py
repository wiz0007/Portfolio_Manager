"""Tests for User.last_activity_at tracking, throttling, and exclusion rules."""
from datetime import timedelta
from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.users.models import User


class UserActivityTrackingTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.password = 'ValidPass123!'
        self.user = User.objects.create_user(
            email='activity.user@example.com',
            password=self.password,
            full_name='Activity User',
        )
        self.staff = User.objects.create_user(
            email='activity.staff@example.com',
            password=self.password,
            full_name='Activity Staff',
            is_staff=True,
        )
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)

    def test_newly_registered_user_starts_with_null_activity(self):
        self.assertIsNone(self.user.last_activity_at)

    def test_anonymous_and_failed_requests_do_not_update_activity(self):
        client = APIClient()
        client.get('/api/v1/portfolios/')  # 401 anonymous
        self.user.refresh_from_db()
        self.assertIsNone(self.user.last_activity_at)

        client.force_login(self.user)
        resp_404 = client.get('/api/v1/portfolios/00000000-0000-0000-0000-000000000099/')
        self.assertEqual(resp_404.status_code, 404)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.last_activity_at)

    def test_health_polling_and_admin_endpoints_are_excluded(self):
        client = APIClient()
        client.force_login(self.user)

        client.get('/api/v1/health/')
        client.get('/api/v1/notifications/')
        client.get('/api/v1/portfolios/?poll=1')
        client.get('/api/v1/portfolios/', HTTP_X_BACKGROUND_POLL='true')

        self.user.refresh_from_db()
        self.assertIsNone(self.user.last_activity_at)

        # Admin panel polling does not count as customer app activity
        with override_settings(ADMIN_ALLOWED_EMAILS='activity.staff@example.com'):
            admin_client = APIClient()
            admin_client.force_login(self.staff)
            resp = admin_client.get('/api/v1/admin/me/')
            self.assertEqual(resp.status_code, 200)
            self.staff.refresh_from_db()
            self.assertIsNone(self.staff.last_activity_at)

    def test_meaningful_activity_updates_and_throttles_at_five_minutes(self):
        client = APIClient()
        client.force_login(self.user)

        resp1 = client.get('/api/v1/portfolios/')
        self.assertEqual(resp1.status_code, 200)
        self.user.refresh_from_db()
        first_ts = self.user.last_activity_at
        self.assertIsNotNone(first_ts)

        # Immediate subsequent request within 5 minutes must not write a new timestamp
        resp2 = client.get('/api/v1/investments/')
        self.assertEqual(resp2.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.last_activity_at, first_ts)

        # Backdate timestamp > 5 minutes ago -> next meaningful request updates it
        older_ts = timezone.now() - timedelta(minutes=6)
        User.objects.filter(pk=self.user.pk).update(last_activity_at=older_ts)

        resp3 = client.get('/api/v1/portfolios/')
        self.assertEqual(resp3.status_code, 200)
        self.user.refresh_from_db()
        self.assertGreater(self.user.last_activity_at, older_ts)

    def test_activity_tracking_db_failure_is_fail_safe_for_customer_requests(self):
        client = APIClient()
        client.force_login(self.user)

        with patch('apps.users.middleware.User.objects.using', side_effect=DatabaseError('transient write failure')):
            resp = client.get('/api/v1/portfolios/')
            self.assertEqual(resp.status_code, 200)

        self.user.refresh_from_db()
        self.assertIsNone(self.user.last_activity_at)

    def test_inactive_user_activity_never_updated(self):
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])

        client = APIClient()
        client.force_authenticate(user=self.user)
        client.get('/api/v1/portfolios/')
        self.user.refresh_from_db()
        self.assertIsNone(self.user.last_activity_at)
