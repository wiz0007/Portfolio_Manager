"""Tests for Sprint 2 Admin User Management APIs, aggregations, and audited status changes."""
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.sessions.models import Session
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import AdminAuditLog
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.audit_service import AdminAuditService
from apps.analytics.models.fx import FXRate
from apps.assets.models.details import EquityDetail, MutualFundDetail
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import User


@override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com,super@example.com')
class AdminUserManagementApiTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.password = 'ValidAdmin123!'
        self.staff = User.objects.create_user(
            email='staff@example.com',
            password=self.password,
            full_name='Staff Operator',
            is_staff=True,
        )
        self.superuser = User.objects.create_superuser(
            email='super@example.com',
            password=self.password,
            full_name='Super Operator',
        )
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)
        AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=True)

        self.alice = User.objects.create_user(
            email='Alice.Investor@example.com',
            password=self.password,
            full_name='Alice Investor',
            email_verified_at=timezone.now(),
            last_activity_at=timezone.now() - timedelta(minutes=10),
        )
        self.bob = User.objects.create_user(
            email='bob.saver@example.com',
            password=self.password,
            full_name='Bob Saver',
            is_active=False,
            is_demo=True,
        )

        self.p_alice_inr = Portfolio.objects.create(user=self.alice, name='Alice Core INR', base_currency='INR')
        self.p_alice_usd = Portfolio.objects.create(user=self.alice, name='Alice Global USD', base_currency='USD')
        self.p_bob = Portfolio.objects.create(user=self.bob, name='Bob Savings', base_currency='INR')

        FXRate.objects.create(
            base_currency='USD',
            quote_currency='INR',
            effective_date=timezone.now().astimezone(ZoneInfo('Asia/Kolkata')).date(),
            rate=Decimal('84.000000'),
        )

        self.inv_alice_eq = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alice_inr,
            category=AssetCategory.EQUITY,
            asset_type='listed_stock',
            display_name='TCS (NSE)',
            currency='INR',
            valuation_method='MARKET_PRICE',
            initial_value=Decimal('50000.0000'),
            current_value=Decimal('60000.0000'),
            is_active=True,
        )
        EquityDetail.objects.create(
            investment=self.inv_alice_eq,
            company_name='TCS Ltd',
            symbol='TCS',
            exchange='NSE',
            quantity=Decimal('25.0000'),
            average_buy_price=Decimal('2000.0000'),
            purchase_date=date(2025, 1, 10),
        )

        # Closed holding must count toward closed_investment_count but NOT active current_portfolio_value
        self.inv_alice_closed = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alice_inr,
            category=AssetCategory.MUTUAL_FUNDS,
            asset_type='mutual_fund',
            display_name='Old Closed Fund',
            currency='INR',
            valuation_method='NAV',
            initial_value=Decimal('10000.0000'),
            current_value=Decimal('12000.0000'),
            is_active=False,
        )
        MutualFundDetail.objects.create(
            investment=self.inv_alice_closed,
            amc_name='PPFAS',
            scheme_name='Parag Parikh Flexi Cap',
            units=Decimal('100.0000'),
            average_purchase_nav=Decimal('100.0000'),
            purchase_date=date(2024, 5, 1),
        )

        # USD holding normalized via FXRate (1000 USD * 84 = 84000 INR)
        self.inv_alice_usd = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alice_usd,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='USD Checking',
            currency='USD',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('1000.0000'),
            current_value=Decimal('1000.0000'),
            is_active=True,
        )

        # Unmapped CHF holding on Bob -> tracked as unconverted rather than blindly added
        bob_chf = Investment.objects.create(
            user=self.bob,
            portfolio=self.p_bob,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='CHF Cash',
            currency='CHF',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('500.0000'),
            current_value=Decimal('500.0000'),
            is_active=True,
        )

        for seeded_inv in (self.inv_alice_eq, self.inv_alice_closed, self.inv_alice_usd, bob_chf):
            InvestmentValuation.objects.create(
                investment=seeded_inv,
                valuation_date=date(2026, 12, 1),
                amount=seeded_inv.current_value,
                currency=seeded_inv.currency,
                valuation_method=seeded_inv.valuation_method,
                source='MANUAL',
            )

        self.client = APIClient()
        self.client.force_authenticate(user=self.staff)

    def test_dual_source_authorization_enforced_across_all_user_endpoints(self):
        non_staff = APIClient()
        non_staff.force_authenticate(user=self.alice)
        for path in (
            '/api/v1/admin/users/',
            f'/api/v1/admin/users/{self.alice.id}/',
            f'/api/v1/admin/users/{self.alice.id}/portfolios/',
            f'/api/v1/admin/users/{self.alice.id}/investments/',
            f'/api/v1/admin/users/{self.alice.id}/activity/',
        ):
            self.assertEqual(non_staff.get(path).status_code, status.HTTP_403_FORBIDDEN)

        self.assertEqual(
            non_staff.patch(
                f'/api/v1/admin/users/{self.bob.id}/status/',
                {'is_active': True, 'reason': 'No'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_user_listing_pagination_search_filters_and_sorting(self):
        resp = self.client.get('/api/v1/admin/users/?page_size=2&ordering=-current_portfolio_value')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 4)
        self.assertEqual(len(resp.data['results']), 2)
        self.assertIsNotNone(resp.data['next'])
        top_user = resp.data['results'][0]
        self.assertEqual(top_user['email'], self.alice.email)
        # 60,000 INR + 84,000 INR (1000 USD * 84), closed 12,000 excluded
        self.assertEqual(top_user['current_portfolio_value'], '144000.00')
        self.assertEqual(top_user['portfolio_count'], 2)
        self.assertEqual(top_user['investment_count'], 3)
        self.assertEqual(top_user['active_investment_count'], 2)
        self.assertEqual(top_user['closed_investment_count'], 1)
        self.assertNotIn('password', top_user)

        # Mixed-case & whitespace search
        s_resp = self.client.get('/api/v1/admin/users/?search=%20ALICE.INVESTOR%20')
        self.assertEqual(s_resp.data['count'], 1)
        self.assertEqual(s_resp.data['results'][0]['id'], str(self.alice.id))

        # SQL-like special characters handled safely by ORM
        sql_resp = self.client.get("/api/v1/admin/users/?search='; DROP TABLE users; --")
        self.assertEqual(sql_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(sql_resp.data['count'], 0)

        # Filters: inactive / demo / verified
        f_resp = self.client.get('/api/v1/admin/users/?is_active=false&is_demo=true')
        self.assertEqual(f_resp.data['count'], 1)
        self.assertEqual(f_resp.data['results'][0]['id'], str(self.bob.id))

        # Unsupported ordering rejected safely with 400
        bad_sort = self.client.get('/api/v1/admin/users/?ordering=__import__')
        self.assertEqual(bad_sort.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_detail_uuid_validation_currency_and_missing_fx(self):
        self.assertEqual(
            self.client.get('/api/v1/admin/users/not-a-uuid/').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get('/api/v1/admin/users/00000000-0000-0000-0000-000000000099/').status_code,
            status.HTTP_404_NOT_FOUND,
        )

        alice_resp = self.client.get(f'/api/v1/admin/users/{self.alice.id}/')
        self.assertEqual(alice_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(alice_resp.data['portfolio_summary']['aggregate_current_value'], '144000.00')
        self.assertEqual(alice_resp.data['portfolio_summary']['valuation_status'], 'COMPLETE')

        # Bob has unmapped CHF holding -> valuation_status PARTIAL_FX & 0.00 INR
        bob_resp = self.client.get(f'/api/v1/admin/users/{self.bob.id}/')
        self.assertEqual(bob_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(bob_resp.data['portfolio_summary']['unconverted_holdings_count'], 1)
        self.assertEqual(bob_resp.data['portfolio_summary']['missing_fx_currencies'], ['CHF'])
        self.assertEqual(bob_resp.data['portfolio_summary']['valuation_status'], 'PARTIAL_FX')
        self.assertEqual(bob_resp.data['portfolio_summary']['aggregate_current_value'], '0.00')

    def test_user_portfolios_investments_and_activity_endpoints(self):
        p_resp = self.client.get(f'/api/v1/admin/users/{self.alice.id}/portfolios/?ordering=-current_valuation')
        self.assertEqual(p_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(p_resp.data['count'], 2)
        names = [p['name'] for p in p_resp.data['results']]
        self.assertNotIn('Bob Savings', names)

        i_resp = self.client.get(f'/api/v1/admin/users/{self.alice.id}/investments/?category=equity')
        self.assertEqual(i_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(i_resp.data['count'], 1)
        self.assertEqual(i_resp.data['results'][0]['asset_details']['symbol'], 'TCS')

        a_resp = self.client.get(f'/api/v1/admin/users/{self.alice.id}/activity/')
        self.assertEqual(a_resp.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(a_resp.data['last_activity_at'])
        self.assertEqual(a_resp.data['admin_status_history'], [])

    def test_status_update_deactivation_session_invalidation_and_audit(self):
        # Alice logs into a real session first
        alice_client = APIClient()
        self.assertEqual(
            alice_client.post('/api/v1/auth/login/', {'email': self.alice.email, 'password': self.password}, format='json').status_code,
            200,
        )
        self.assertEqual(alice_client.get('/api/v1/portfolios/').status_code, 200)
        self.assertGreaterEqual(Session.objects.count(), 1)

        # Deactivate Alice
        deact_resp = self.client.patch(
            f'/api/v1/admin/users/{self.alice.id}/status/',
            {'is_active': False, 'reason': '<b>Compliance</b> review hold'},
            format='json',
        )
        self.assertEqual(deact_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(deact_resp.data['changed'])
        self.assertGreaterEqual(deact_resp.data['sessions_invalidated'], 1)

        self.alice.refresh_from_db()
        self.assertFalse(self.alice.is_active)
        # All portfolios & financial items preserved
        self.assertEqual(Portfolio.objects.filter(user=self.alice).count(), 2)
        self.assertEqual(Investment.objects.filter(user=self.alice).count(), 3)

        # Alice's previously valid session cookie is now rejected
        self.assertIn(alice_client.get('/api/v1/portfolios/').status_code, (401, 403))

        # Audit log recorded
        audit = AdminAuditLog.objects.get(target_type='User', target_id=str(self.alice.id), action='USER_DEACTIVATED')
        self.assertEqual(audit.changes, {'is_active': {'before': True, 'after': False}})
        self.assertEqual(audit.reason, '<b>Compliance</b> review hold')

        # Idempotent re-submission does not create duplicate audit log
        idem_resp = self.client.patch(
            f'/api/v1/admin/users/{self.alice.id}/status/',
            {'is_active': False, 'reason': 'Repeat'},
            format='json',
        )
        self.assertEqual(idem_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(idem_resp.data['changed'])
        self.assertEqual(AdminAuditLog.objects.filter(target_type='User', target_id=str(self.alice.id)).count(), 1)

        # Re-activate Alice
        act_resp = self.client.patch(
            f'/api/v1/admin/users/{self.alice.id}/status/',
            {'is_active': True, 'reason': 'Review cleared'},
            format='json',
        )
        self.assertEqual(act_resp.status_code, status.HTTP_200_OK)
        self.alice.refresh_from_db()
        self.assertTrue(self.alice.is_active)

    def test_status_update_guards_self_superuser_extra_fields_and_audit_rollback(self):
        # Self-deactivation rejected
        self_resp = self.client.patch(
            f'/api/v1/admin/users/{self.staff.id}/status/',
            {'is_active': False, 'reason': 'Oops'},
            format='json',
        )
        self.assertEqual(self_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Ordinary staff cannot deactivate superuser
        super_resp = self.client.patch(
            f'/api/v1/admin/users/{self.superuser.id}/status/',
            {'is_active': False, 'reason': 'Attempted takeover'},
            format='json',
        )
        self.assertEqual(super_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Reject privilege escalation / arbitrary user fields
        bad_fields = self.client.patch(
            f'/api/v1/admin/users/{self.alice.id}/status/',
            {'is_active': False, 'is_staff': True, 'is_superuser': True, 'reason': 'Bad'},
            format='json',
        )
        self.assertEqual(bad_fields.status_code, status.HTTP_400_BAD_REQUEST)

        # Blank or missing reason rejected
        blank_reason = self.client.patch(
            f'/api/v1/admin/users/{self.alice.id}/status/',
            {'is_active': False, 'reason': '   '},
            format='json',
        )
        self.assertEqual(blank_reason.status_code, status.HTTP_400_BAD_REQUEST)

        # Atomic rollback if audit write fails
        with patch.object(AdminAuditService, 'log_action', side_effect=RuntimeError('Audit DB write failed')):
            with self.assertRaises(RuntimeError):
                self.client.patch(
                    f'/api/v1/admin/users/{self.alice.id}/status/',
                    {'is_active': False, 'reason': 'Should roll back'},
                    format='json',
                )
        self.alice.refresh_from_db()
        self.assertTrue(self.alice.is_active)

    def test_deactivation_bumps_session_version_and_guards_last_superuser(self):
        # Monotonic session_version bump invalidates session auth hashes atomically (SEC-03)
        prev_version = self.alice.session_version
        prev_hash = self.alice.get_session_auth_hash()

        resp = self.client.patch(
            f'/api/v1/admin/users/{self.alice.id}/status/',
            {'is_active': False, 'reason': 'Session version bump check'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.session_version, prev_version + 1)
        self.assertNotEqual(self.alice.get_session_auth_hash(), prev_hash)

        # Last active superuser invariant protected (SEC-04)
        super_client = APIClient()
        super_client.force_authenticate(user=self.superuser)

        second_super = User.objects.create_superuser(
            email='second.super@example.com',
            password=self.password,
            full_name='Second Superuser',
        )
        AdminAllowlistService.bootstrap_entry(email=second_super.email, enable=True)

        with override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com,super@example.com,second.super@example.com'):
            ok_resp = super_client.patch(
                f'/api/v1/admin/users/{second_super.id}/status/',
                {'is_active': False, 'reason': 'Rotation offboarding'},
                format='json',
            )
            self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)

            last_resp = super_client.patch(
                f'/api/v1/admin/users/{self.superuser.id}/status/',
                {'is_active': False, 'reason': 'Attempt self or last superuser'},
                format='json',
            )
            self.assertEqual(last_resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertGreaterEqual(
                User.objects.filter(is_active=True, is_superuser=True).count(),
                1,
            )

    def test_read_access_audit_fail_closed_headers_and_bounded_query_validation(self):
        # Successful read responses carry no-store cache headers and emit safe read audit logs (SEC-08, SEC-13)
        search_secret = 'Alice.Investor@unique-term'
        list_resp = self.client.get(f'/api/v1/admin/users/?search={search_secret}&page_size=2&ordering=current_portfolio_value')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp['Cache-Control'], 'private, no-store')
        self.assertEqual(list_resp['Pragma'], 'no-cache')

        read_log = AdminAuditLog.objects.filter(
            actor=self.staff,
            action='ADMIN_USER_LIST_VIEWED',
            target_type='User',
        ).latest('created_at')
        self.assertTrue(read_log.changes.get('has_search'))
        self.assertNotIn(search_secret, str(read_log.changes))
        self.assertNotIn('144000', str(read_log.changes))

        detail_resp = self.client.get(f'/api/v1/admin/users/{self.alice.id}/')
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp['Cache-Control'], 'private, no-store')
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.staff,
                action='ADMIN_USER_DETAIL_VIEWED',
                target_id=str(self.alice.id),
            ).exists()
        )

        # Read audit failure must fail closed rather than leak financial records
        with patch.object(AdminAuditService, 'log_read_access', side_effect=RuntimeError('Audit DB down')):
            with self.assertRaises(RuntimeError):
                self.client.get(f'/api/v1/admin/users/{self.alice.id}/')
            with self.assertRaises(RuntimeError):
                self.client.get(f'/api/v1/admin/users/{self.alice.id}/portfolios/')

        # Bounded query parameter validation (REL-04)
        self.assertEqual(
            self.client.get(f'/api/v1/admin/users/?search={"a" * 121}').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get('/api/v1/admin/users/?page_size=500').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get('/api/v1/admin/users/?page_size=0').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get('/api/v1/admin/users/?joined_after=2026-05-10&joined_before=2026-05-01').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get('/api/v1/admin/users/?min_portfolios=-1').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(f'/api/v1/admin/users/{self.alice.id}/investments/?category=invalid_cat').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(f'/api/v1/admin/users/{self.alice.id}/portfolios/?currency=INVALID').status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # SQL-level pagination of current_portfolio_value across page boundaries (REL-02)
        p1 = self.client.get('/api/v1/admin/users/?page=1&page_size=2&ordering=-current_portfolio_value')
        p2 = self.client.get('/api/v1/admin/users/?page=2&page_size=2&ordering=-current_portfolio_value')
        self.assertEqual(p1.status_code, status.HTTP_200_OK)
        self.assertEqual(p2.status_code, status.HTTP_200_OK)
        self.assertEqual(p1.data['results'][0]['id'], str(self.alice.id))
        combined_ids = {r['id'] for r in p1.data['results']} | {r['id'] for r in p2.data['results']}
        self.assertEqual(len(combined_ids), 4)

        # DB-paginated portfolios endpoint respects ordering & page_size (REL-03)
        pf_page1 = self.client.get(f'/api/v1/admin/users/{self.alice.id}/portfolios/?page=1&page_size=1&ordering=-current_valuation')
        self.assertEqual(pf_page1.status_code, status.HTTP_200_OK)
        self.assertEqual(pf_page1.data['count'], 2)
        self.assertEqual(len(pf_page1.data['results']), 1)
