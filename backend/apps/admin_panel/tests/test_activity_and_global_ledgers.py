"""Regression tests for Sprint 4 Admin Activity Logs, >30d Inactivity, and Global Valuations/Transactions."""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import AdminAuditLog
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import User


@override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com')
class AdminActivityAndGlobalLedgersTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.password = 'StrongPass123!'
        self.now = timezone.now()

        self.staff = User.objects.create_user(
            email='staff@example.com',
            password=self.password,
            full_name='Staff Admin',
            is_staff=True,
        )
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)

        self.unallowlisted_staff = User.objects.create_user(
            email='other.staff@example.com',
            password=self.password,
            full_name='Other Staff',
            is_staff=True,
        )

        # Active user (10 days since activity -> NOT inactive)
        self.recent_user = User.objects.create_user(
            email='recent@example.com',
            password=self.password,
            full_name='Recent Investor',
            email_verified_at=self.now - timedelta(days=20),
            last_login=self.now - timedelta(days=12),
            last_activity_at=self.now - timedelta(days=10),
        )
        User.objects.filter(pk=self.recent_user.pk).update(date_joined=self.now - timedelta(days=25))

        # Exact 30-day boundary user -> NOT strictly more than 30 days
        self.boundary_user = User.objects.create_user(
            email='boundary30@example.com',
            password=self.password,
            full_name='Boundary Investor',
            last_login=self.now - timedelta(days=30),
            last_activity_at=self.now - timedelta(days=30),
        )
        User.objects.filter(pk=self.boundary_user.pk).update(date_joined=self.now - timedelta(days=40))

        # Stale user: 31 days inactive -> MUST trigger > 30d inactivity alert
        self.stale_user = User.objects.create_user(
            email='stale31@example.com',
            password=self.password,
            full_name='Stale Investor',
            last_login=self.now - timedelta(days=35),
            last_activity_at=self.now - timedelta(days=31),
        )
        User.objects.filter(pk=self.stale_user.pk).update(date_joined=self.now - timedelta(days=60))

        # Demo user who never logged in after joining 45 days ago -> REGISTERED_ONLY > 30d inactive
        self.demo_dormant = User.objects.create_user(
            email='dormant.demo@example.com',
            password=self.password,
            full_name='Dormant Demo User',
            is_demo=True,
        )
        User.objects.filter(pk=self.demo_dormant.pk).update(date_joined=self.now - timedelta(days=45))

        # Portfolios created at different dates
        self.p_recent = Portfolio.objects.create(
            user=self.recent_user,
            name='Recent Core Portfolio',
            base_currency='INR',
        )
        self.p_stale = Portfolio.objects.create(
            user=self.stale_user,
            name='Stale Legacy Portfolio',
            base_currency='USD',
        )
        Portfolio.objects.filter(pk=self.p_stale.pk).update(created_at=self.now - timedelta(days=50))

        # Investments, Valuations & Transactions
        self.inv_eq = Investment.objects.create(
            user=self.recent_user,
            portfolio=self.p_recent,
            category=AssetCategory.EQUITY,
            asset_type='STOCK',
            display_name='Infosys Ltd',
            currency='INR',
            initial_value=Decimal('50000.0000'),
            current_value=Decimal('62000.0000'),
            acquisition_date=date(2026, 1, 15),
        )
        self.inv_usd = Investment.objects.create(
            user=self.stale_user,
            portfolio=self.p_stale,
            category=AssetCategory.CRYPTO,
            asset_type='TOKEN',
            display_name='Bitcoin Vault',
            currency='USD',
            initial_value=Decimal('1000.0000'),
            current_value=Decimal('1500.0000'),
            acquisition_date=date(2025, 11, 10),
        )

        self.val_inr = InvestmentValuation.objects.create(
            investment=self.inv_eq,
            valuation_date=date(2026, 12, 1),
            amount=Decimal('62000.0000'),
            currency='INR',
            valuation_method='MARKET_PRICE',
            source='MARKET_FEED',
            source_reference='NSE:INFY',
            created_by=self.recent_user,
        )
        self.val_usd = InvestmentValuation.objects.create(
            investment=self.inv_usd,
            valuation_date=date(2026, 11, 1),
            amount=Decimal('1500.0000'),
            currency='USD',
            valuation_method='MANUAL',
            source='USER_ENTRY',
            source_reference='manual-ledger',
            created_by=self.stale_user,
        )

        self.tx_buy = InvestmentTransaction.objects.create(
            investment=self.inv_eq,
            portfolio=self.p_recent,
            user=self.recent_user,
            transaction_type='BUY',
            transaction_date=date(2026, 1, 15),
            units=Decimal('30.00000000'),
            price_per_unit=Decimal('1666.6667'),
            amount=Decimal('50000.0000'),
            gross_amount=Decimal('50000.0000'),
            currency='INR',
            notes='Initial tranche',
        )
        self.tx_rev = InvestmentTransaction.objects.create(
            investment=self.inv_eq,
            portfolio=self.p_recent,
            user=self.recent_user,
            transaction_type='REVERSAL',
            transaction_date=date(2026, 1, 20),
            amount=Decimal('50000.0000'),
            gross_amount=Decimal('50000.0000'),
            currency='INR',
            reversal_of=self.tx_buy,
            reversal_reason='Duplicate entry correction',
        )
        self.tx_usd = InvestmentTransaction.objects.create(
            investment=self.inv_usd,
            portfolio=self.p_stale,
            user=self.stale_user,
            transaction_type='DEPOSIT',
            transaction_date=date(2025, 11, 10),
            amount=Decimal('1000.0000'),
            gross_amount=Decimal('1000.0000'),
            currency='USD',
            notes='Cold wallet deposit',
        )

    def _auth_client(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_login(user)
        return client

    def test_endpoints_enforce_dual_admin_auth_and_log_read_audits(self):
        endpoints = [
            '/api/v1/admin/valuations/',
            '/api/v1/admin/transactions/',
            '/api/v1/admin/activity-logs/',
            '/api/v1/admin/activity-logs/inactivity/',
        ]

        anon = self._auth_client()
        non_staff = self._auth_client(self.recent_user)
        unlisted = self._auth_client(self.unallowlisted_staff)
        admin = self._auth_client(self.staff)

        for ep in endpoints:
            self.assertEqual(anon.get(ep).status_code, status.HTTP_401_UNAUTHORIZED)
            self.assertEqual(non_staff.get(ep).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(unlisted.get(ep).status_code, status.HTTP_403_FORBIDDEN)

            resp = admin.get(ep)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertIn('no-store', resp['Cache-Control'])

        logged_actions = set(AdminAuditLog.objects.values_list('action', flat=True))
        self.assertTrue(
            {
                'ADMIN_VALUATION_LIST_VIEWED',
                'ADMIN_TRANSACTION_LIST_VIEWED',
                'ADMIN_ACTIVITY_LOG_LIST_VIEWED',
                'ADMIN_USER_INACTIVITY_VIEWED',
            }.issubset(logged_actions)
        )

    def test_activity_logs_track_portfolio_creation_user_presence_and_strict_30d_inactivity(self):
        client = self._auth_client(self.staff)
        archive_resp = client.post(
            f'/api/v1/admin/portfolios/{self.p_stale.id}/archive/',
            {'reason': 'Dormant portfolio audit check'},
            format='json',
        )
        self.assertEqual(archive_resp.status_code, status.HTTP_200_OK)

        resp = client.get('/api/v1/admin/activity-logs/?page_size=100')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()

        # Verify summary counts strictly reflect > 30 day threshold (stale_user + demo_dormant = 2)
        summary = data['summary']
        self.assertEqual(summary['min_inactivity_days'], 30)
        self.assertEqual(summary['inactive_over_threshold_count'], 2)
        self.assertEqual(summary['portfolios_created_total'], 2)

        events = data['results']
        event_types = {e['event_type'] for e in events}
        self.assertIn('PORTFOLIO_CREATED', event_types)
        self.assertIn('USER_REGISTERED', event_types)
        self.assertIn('USER_LOGIN', event_types)
        self.assertIn('USER_LAST_ACTIVE', event_types)
        self.assertIn('USER_INACTIVE_ALERT', event_types)
        self.assertIn('INVESTMENT_CREATED', event_types)
        self.assertIn('ADMIN_AUDIT', event_types)

        # Read-audit logs (e.g. *_VIEWED) should be hidden by default
        read_audit_events = [
            e for e in events
            if e['event_type'] == 'ADMIN_AUDIT' and str(e['metadata'].get('action', '')).endswith('_VIEWED')
        ]
        self.assertEqual(read_audit_events, [])

        # Inactivity alert emitted ONLY for >30d inactive users (stale31 & dormant.demo), NOT boundary30 or recent
        inactive_alerts = [e for e in events if e['event_type'] == 'USER_INACTIVE_ALERT']
        alert_emails = {e['user']['email'] for e in inactive_alerts}
        self.assertEqual(alert_emails, {'stale31@example.com', 'dormant.demo@example.com'})

        # Verify user_inactivity metadata on active/boundary vs stale user events
        recent_events = [e for e in events if e.get('user') and e['user']['email'] == 'recent@example.com']
        self.assertTrue(len(recent_events) > 0)
        for ev in recent_events:
            self.assertFalse(ev['user_inactivity']['is_inactive_alert'])
            self.assertIsNone(ev['user_inactivity']['inactivity_period_days'])
            self.assertIsNone(ev['user_inactivity']['inactivity_period_label'])

        boundary_events = [e for e in events if e.get('user') and e['user']['email'] == 'boundary30@example.com']
        self.assertTrue(len(boundary_events) > 0)
        for ev in boundary_events:
            self.assertFalse(ev['user_inactivity']['is_inactive_alert'])
            self.assertIsNone(ev['user_inactivity']['inactivity_period_days'])

        # Portfolio creation event filter
        p_resp = client.get('/api/v1/admin/activity-logs/?event_type=PORTFOLIO_CREATED')
        self.assertEqual(p_resp.status_code, status.HTTP_200_OK)
        p_names = {e['portfolio']['name'] for e in p_resp.json()['results']}
        self.assertEqual(p_names, {'Recent Core Portfolio', 'Stale Legacy Portfolio'})

    def test_inactivity_report_enforces_strict_30_day_threshold_and_presence_fields(self):
        client = self._auth_client(self.staff)

        # Default inactive_only=true returns ONLY users strictly > 30 days inactive
        resp = client.get('/api/v1/admin/activity-logs/inactivity/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()
        self.assertTrue(body['summary']['inactive_only'])
        self.assertEqual(body['summary']['inactive_over_threshold_count'], 2)
        returned_emails = [r['user']['email'] for r in body['results']]
        self.assertEqual(returned_emails, ['dormant.demo@example.com', 'stale31@example.com'])
        self.assertEqual(body['results'][0]['inactivity_period_days'], 45)
        self.assertEqual(body['results'][0]['inactivity_period_label'], '45 days inactive')
        self.assertEqual(body['results'][1]['inactivity_period_days'], 31)
        self.assertEqual(body['results'][1]['portfolio_count'], 1)
        self.assertIsNotNone(body['results'][1]['latest_portfolio_created_at'])

        # inactive_only=false returns all 5 users, but <=30d users still have null inactivity_period_days
        all_resp = client.get('/api/v1/admin/activity-logs/inactivity/?inactive_only=false&demo_mode=GENUINE')
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        by_email = {r['user']['email']: r for r in all_resp.json()['results']}
        self.assertNotIn('dormant.demo@example.com', by_email)
        self.assertFalse(by_email['recent@example.com']['is_inactive_alert'])
        self.assertIsNone(by_email['recent@example.com']['inactivity_period_days'])
        self.assertFalse(by_email['boundary30@example.com']['is_inactive_alert'])
        self.assertIsNone(by_email['boundary30@example.com']['inactivity_period_days'])
        self.assertTrue(by_email['stale31@example.com']['is_inactive_alert'])
        self.assertEqual(by_email['stale31@example.com']['inactivity_period_days'], 31)

        # Invalid threshold rejected
        bad_resp = client.get('/api/v1/admin/activity-logs/inactivity/?min_inactivity_days=0')
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_global_valuations_and_transactions_endpoints_filtering_and_ordering(self):
        client = self._auth_client(self.staff)

        val_resp = client.get('/api/v1/admin/valuations/?valuation_method=MARKET_PRICE&currency=INR')
        self.assertEqual(val_resp.status_code, status.HTTP_200_OK)
        val_rows = val_resp.json()['results']
        self.assertEqual(len(val_rows), 1)
        self.assertEqual(val_rows[0]['investment']['display_name'], 'Infosys Ltd')
        self.assertEqual(val_rows[0]['owner']['email'], 'recent@example.com')
        self.assertEqual(val_rows[0]['portfolio']['name'], 'Recent Core Portfolio')
        self.assertEqual(val_rows[0]['source_reference'], 'NSE:INFY')

        tx_rev_resp = client.get('/api/v1/admin/transactions/?is_reversal=true')
        self.assertEqual(tx_rev_resp.status_code, status.HTTP_200_OK)
        rev_rows = tx_rev_resp.json()['results']
        self.assertEqual(len(rev_rows), 1)
        self.assertEqual(rev_rows[0]['transaction_type'], 'REVERSAL')
        self.assertEqual(rev_rows[0]['reversal_reason'], 'Duplicate entry correction')

        tx_usd_resp = client.get('/api/v1/admin/transactions/?search=Cold%20wallet&currency=USD')
        self.assertEqual(tx_usd_resp.status_code, status.HTTP_200_OK)
        usd_rows = tx_usd_resp.json()['results']
        self.assertEqual(len(usd_rows), 1)
        self.assertEqual(usd_rows[0]['owner']['email'], 'stale31@example.com')
