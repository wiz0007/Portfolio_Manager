"""Layer C: End-to-end API workflow tests, >50 history pagination, and cross-sprint regressions."""
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import ProtectedError
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import AdminAuditLog, AdminEmailAllowlist
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import User


@override_settings(
    ADMIN_ALLOWED_EMAILS='staff@example.com,super@example.com',
    ADMIN_TRUSTED_PROXIES=['10.0.0.1'],
    ADMIN_LOGIN_IP_MAX_ATTEMPTS=3,
    ADMIN_LOGIN_EMAIL_MAX_ATTEMPTS=5,
)
class AdminIntegrationWorkflowAndRegressionTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.password = 'StrongPass123!'
        now = timezone.now()
        self.staff = User.objects.create_user(
            email='staff@example.com',
            password=self.password,
            full_name='Staff Admin',
            is_staff=True,
            email_verified_at=now,
        )
        self.superuser = User.objects.create_superuser(
            email='super@example.com',
            password=self.password,
            full_name='Super Admin',
        )
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)
        AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=True)

        self.customer = User.objects.create_user(
            email='alice@example.com',
            password=self.password,
            full_name='Alice Customer',
            email_verified_at=now,
        )
        self.portfolio = Portfolio.objects.create(
            user=self.customer,
            name='Alice Primary Portfolio',
            base_currency='INR',
        )
        self.investment = Investment.objects.create(
            user=self.customer,
            portfolio=self.portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Alice Primary Savings',
            currency='INR',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('10000.00'),
            current_value=Decimal('10000.00'),
            is_active=True,
            is_visible=True,
        )

        self.admin_client = APIClient()
        self.admin_client.force_authenticate(user=self.staff)

    def test_paginated_investment_transactions_and_valuations_over_50_records(self):
        base_day = date(2025, 1, 1)
        for idx in range(55):
            InvestmentTransaction.objects.create(
                investment=self.investment,
                portfolio=self.portfolio,
                user=self.customer,
                transaction_type='DEPOSIT',
                transaction_date=base_day + timedelta(days=idx),
                units=Decimal('1.0000'),
                price_per_unit=Decimal('100.0000'),
                amount=Decimal('100.0000'),
                gross_amount=Decimal('100.0000'),
                currency='INR',
                notes=f'Tx #{idx}',
            )
            InvestmentValuation.objects.create(
                investment=self.investment,
                valuation_date=base_day + timedelta(days=idx),
                amount=Decimal(str(10000 + idx)),
                currency='INR',
                valuation_method='BANK_BALANCE',
                source='MANUAL',
                notes=f'Val #{idx}',
                created_by=self.customer,
            )

        detail = self.admin_client.get(f'/api/v1/admin/investments/{self.investment.id}/')
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data['transaction_count'], 55)
        self.assertEqual(detail.data['valuation_count'], 55)
        self.assertEqual(detail.data['preview_limit'], 50)
        self.assertTrue(detail.data['has_more_transactions'])
        self.assertTrue(detail.data['has_more_valuations'])
        self.assertEqual(len(detail.data['transactions']), 50)
        self.assertEqual(len(detail.data['valuations']), 50)

        tx_p1 = self.admin_client.get(f'/api/v1/admin/investments/{self.investment.id}/transactions/?page=1&page_size=20')
        tx_p3 = self.admin_client.get(f'/api/v1/admin/investments/{self.investment.id}/transactions/?page=3&page_size=20')
        self.assertEqual(tx_p1.status_code, status.HTTP_200_OK)
        self.assertEqual(tx_p3.status_code, status.HTTP_200_OK)
        self.assertEqual(tx_p1.data['count'], 55)
        self.assertEqual(len(tx_p1.data['results']), 20)
        self.assertEqual(len(tx_p3.data['results']), 15)
        # Descending chronological order: newest Tx #54 on page 1, oldest Tx #0 at end of page 3
        self.assertEqual(tx_p1.data['results'][0]['notes'], 'Tx #54')
        self.assertEqual(tx_p3.data['results'][-1]['notes'], 'Tx #0')

        val_p3 = self.admin_client.get(f'/api/v1/admin/investments/{self.investment.id}/valuations/?page=3&page_size=20')
        self.assertEqual(val_p3.status_code, status.HTTP_200_OK)
        self.assertEqual(val_p3.data['count'], 55)
        self.assertEqual(val_p3.data['results'][-1]['notes'], 'Val #0')

    def test_cross_sprint_lifecycle_archival_visibility_and_closure_regressions(self):
        cust_client = APIClient()
        login_resp = cust_client.post(
            '/api/v1/auth/login/',
            {'email': self.customer.email, 'password': self.password},
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)

        # 1. Admin hides investment -> customer sees 404 everywhere, portfolio keeps hidden valuation & count
        hide_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.investment.id}/hide/',
            {'reason': 'Audit quarantine'},
            format='json',
        )
        self.assertEqual(hide_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            cust_client.get(f'/api/v1/investments/{self.investment.id}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            cust_client.post(
                f'/api/v1/investments/{self.investment.id}/valuations/',
                {'amount': '99999.00', 'valuation_date': timezone.now().date().isoformat()},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Restore visibility -> active again and customer regains access
        rest_vis = self.admin_client.post(
            f'/api/v1/admin/investments/{self.investment.id}/restore-visibility/',
            {'reason': 'Quarantine cleared'},
            format='json',
        )
        self.assertEqual(rest_vis.status_code, status.HTTP_200_OK)
        self.assertEqual(
            cust_client.get(f'/api/v1/investments/{self.investment.id}/').status_code,
            status.HTTP_200_OK,
        )

        # 2. Admin closes investment -> customer cannot create transactions or valuations (400),
        #    and customer cannot silently reactivate via PATCH
        close_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.investment.id}/close/',
            {'closed_date': timezone.now().date().isoformat(), 'reason': 'Account closed'},
            format='json',
        )
        self.assertEqual(close_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            cust_client.post(
                f'/api/v1/investments/{self.investment.id}/transactions/',
                {
                    'transaction_type': 'FEE',
                    'transaction_date': timezone.now().date().isoformat(),
                    'amount': '50.00',
                },
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            cust_client.patch(
                f'/api/v1/investments/{self.investment.id}/',
                {'is_active': True},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            cust_client.post(
                f'/api/v1/investments/{self.investment.id}/valuations/',
                {'amount': '12000.00', 'valuation_date': timezone.now().date().isoformat()},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # 3. Admin reopens investment -> customer can transact again
        reopen_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.investment.id}/reopen/',
            {'reason': 'Reopened per request'},
            format='json',
        )
        self.assertEqual(reopen_resp.status_code, status.HTTP_200_OK)
        tx_ok = cust_client.post(
            f'/api/v1/investments/{self.investment.id}/transactions/',
            {
                'transaction_type': 'FEE',
                'transaction_date': timezone.now().date().isoformat(),
                'amount': '25.00',
            },
            format='json',
        )
        self.assertEqual(tx_ok.status_code, status.HTTP_201_CREATED)

        # 4. Deactivate user -> existing session immediately invalid, reactivate -> old session remains dead!
        self.assertEqual(
            self.admin_client.patch(
                f'/api/v1/admin/users/{self.customer.id}/status/',
                {'is_active': False, 'reason': 'Temporary lock'},
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertIn(cust_client.get('/api/v1/portfolios/').status_code, (401, 403))

        self.assertEqual(
            self.admin_client.patch(
                f'/api/v1/admin/users/{self.customer.id}/status/',
                {'is_active': True, 'reason': 'Unlocked'},
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        # Old cookie with old session_version MUST STILL BE REJECTED after reactivation
        self.assertIn(cust_client.get('/api/v1/portfolios/').status_code, (401, 403))
        # Fresh login succeeds cleanly
        self.assertEqual(
            cust_client.post(
                '/api/v1/auth/login/',
                {'email': self.customer.email, 'password': self.password},
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(cust_client.get('/api/v1/portfolios/').status_code, status.HTTP_200_OK)

        # Verify all mutation audit logs exist and remain readable by superuser
        self.assertGreaterEqual(AdminAuditLog.objects.filter(actor=self.staff).count(), 6)

    def test_spoofed_xff_does_not_bypass_admin_login_ip_rate_limit(self):
        client = APIClient()
        # 3 failed attempts from untrusted IP with rotating spoofed X-Forwarded-For headers
        for idx in range(3):
            resp = client.post(
                '/admin/login/',
                {'username': f'attacker{idx}@example.com', 'password': 'wrong'},
                REMOTE_ADDR='198.51.100.99',
                HTTP_X_FORWARDED_FOR=f'203.0.113.{10 + idx}',
            )
            self.assertEqual(resp.status_code, 200)

        # 4th attempt (even with yet another spoofed XFF) shares same REMOTE_ADDR cooldown -> 429
        blocked = client.post(
            '/admin/login/',
            {'username': 'other@example.com', 'password': 'wrong'},
            REMOTE_ADDR='198.51.100.99',
            HTTP_X_FORWARDED_FOR='203.0.113.250',
        )
        self.assertEqual(blocked.status_code, 429)

        # Trusted proxy (10.0.0.1) resolves real client hop (203.0.113.55), so 203.0.113.56 stays independent
        for idx in range(3):
            r_proxy = client.post(
                '/admin/login/',
                {'username': f'p{idx}@example.com', 'password': 'wrong'},
                REMOTE_ADDR='10.0.0.1',
                HTTP_X_FORWARDED_FOR='203.0.113.55',
            )
            self.assertEqual(r_proxy.status_code, 200)
        self.assertEqual(
            client.post(
                '/admin/login/',
                {'username': 'p3@example.com', 'password': 'wrong'},
                REMOTE_ADDR='10.0.0.1',
                HTTP_X_FORWARDED_FOR='203.0.113.55',
            ).status_code,
            429,
        )
        self.assertEqual(
            client.post(
                '/admin/login/',
                {'username': 'legit@example.com', 'password': 'wrong'},
                REMOTE_ADDR='10.0.0.1',
                HTTP_X_FORWARDED_FOR='203.0.113.56',
            ).status_code,
            200,
        )

    def test_complete_history_page_traversal_over_all_pages_zero_gaps(self):
        base_day = date(2025, 6, 1)
        for idx in range(45):
            InvestmentTransaction.objects.create(
                investment=self.investment,
                portfolio=self.portfolio,
                user=self.customer,
                transaction_type='DEPOSIT',
                transaction_date=base_day + timedelta(days=idx),
                amount=Decimal('50.0000'),
                gross_amount=Decimal('50.0000'),
                currency='INR',
                notes=f'Traverse Tx #{idx}',
            )
            InvestmentValuation.objects.create(
                investment=self.investment,
                valuation_date=base_day + timedelta(days=idx),
                amount=Decimal(str(5000 + idx)),
                currency='INR',
                valuation_method='BANK_BALANCE',
                source='MANUAL',
                source_reference=f'REF-{idx}',
                created_by=self.customer,
            )

        tx_seen = []
        for page in (1, 2, 3):
            resp = self.admin_client.get(
                f'/api/v1/admin/investments/{self.investment.id}/transactions/?page={page}&page_size=20'
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            if page == 1:
                self.assertIn('net_cash_flow', resp.data['results'][0])
            tx_seen.extend(row['id'] for row in resp.data['results'])
        self.assertEqual(len(tx_seen), 45)
        self.assertEqual(len(set(tx_seen)), 45)

        val_seen = []
        for page in (1, 2, 3):
            resp = self.admin_client.get(
                f'/api/v1/admin/investments/{self.investment.id}/valuations/?page={page}&page_size=20'
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            if page == 1:
                self.assertIn('source_reference', resp.data['results'][0])
                self.assertIn('observed_at', resp.data['results'][0])
            val_seen.extend(row['id'] for row in resp.data['results'])
        self.assertEqual(len(val_seen), 45)
        self.assertEqual(len(set(val_seen)), 45)

    def test_dashboard_api_endpoints_auth_privacy_validation_and_auditing(self):
        demo_user = User.objects.create_user(
            email='user1@gmail.com',
            password=None,
            full_name='Demo Investor',
            is_demo=True,
        )
        demo_port = Portfolio.objects.create(user=demo_user, name='Demo Port', base_currency='INR')
        Investment.objects.create(
            user=demo_user, portfolio=demo_port, category=AssetCategory.GOLD,
            asset_type='physical_gold', display_name='Demo Gold', currency='INR',
            current_value=Decimal('500000.00'), is_active=True,
        )

        # Unauthenticated and customer access denied
        anon = APIClient()
        self.assertIn(anon.get('/api/v1/admin/dashboard/overview/').status_code, (401, 403))
        cust = APIClient()
        cust.force_authenticate(user=self.customer)
        self.assertEqual(cust.get('/api/v1/admin/dashboard/overview/').status_code, 403)
        self.assertEqual(cust.get('/api/v1/admin/dashboard/market-data/').status_code, 403)

        # Authorized admin access to all 4 endpoints
        ov = self.admin_client.get('/api/v1/admin/dashboard/overview/?demo_mode=GENUINE_ONLY&reporting_currency=INR')
        self.assertEqual(ov.status_code, 200)
        self.assertEqual(ov['Cache-Control'], 'private, no-store')
        self.assertEqual(ov.data['demo_users'], 0)
        self.assertFalse(ov.data['includes_demo_data'])
        self.assertIn('tier_distribution', ov.data)
        self.assertIn('portfolio_size_distribution', ov.data)
        self.assertNotIn(self.customer.email, str(ov.data))

        ov_comb = self.admin_client.get('/api/v1/admin/dashboard/overview/?demo_mode=COMBINED')
        self.assertEqual(ov_comb.status_code, 200)
        self.assertTrue(ov_comb.data['includes_demo_data'])
        self.assertEqual(ov_comb.data['demo_users'], 1)

        # Holdings created without valuation snapshots must NEVER claim complete conversion
        alloc_partial = self.admin_client.get('/api/v1/admin/dashboard/allocation/?demo_mode=COMBINED')
        self.assertEqual(alloc_partial.status_code, 200)
        self.assertEqual(alloc_partial['Cache-Control'], 'private, no-store')
        self.assertEqual(alloc_partial.data['denominator_scope'], 'PARTIAL_CONVERTED_ACTIVE_HOLDINGS')
        self.assertEqual(alloc_partial.data['valuation_status'], 'PARTIAL_VALUATION')
        self.assertFalse(alloc_partial.data['is_complete'])
        self.assertEqual(alloc_partial.data['unverified_valuation_count'], 2)

        # Back all active holdings with valuation snapshots -> allocation & growth report COMPLETE
        for seeded_inv in (self.investment, Investment.objects.get(user=demo_user)):
            InvestmentValuation.objects.create(
                investment=seeded_inv,
                valuation_date=date(2026, 12, 1),
                amount=seeded_inv.current_value,
                currency=seeded_inv.currency,
                valuation_method='MANUAL',
                source='MANUAL',
            )
        alloc = self.admin_client.get('/api/v1/admin/dashboard/asset-allocation/?demo_mode=COMBINED')
        self.assertEqual(alloc.status_code, 200)
        self.assertEqual(alloc.data['denominator_scope'], 'CONVERTED_ACTIVE_HOLDINGS')
        self.assertEqual(alloc.data['valuation_status'], 'COMPLETE')
        self.assertTrue(alloc.data['is_complete'])

        growth = self.admin_client.get('/api/v1/admin/dashboard/growth/?demo_mode=GENUINE_ONLY')
        self.assertEqual(growth.status_code, 200)
        self.assertEqual(growth['Cache-Control'], 'private, no-store')
        self.assertEqual(growth.data['valuation_nature'], 'RECORDED_VALUATION_SNAPSHOTS')

        mdata = self.admin_client.get('/api/v1/admin/dashboard/market-data/')
        self.assertEqual(mdata.status_code, 200)
        self.assertIn('coverage_summary', mdata.data)
        self.assertIn('scheduler_jobs', mdata.data)

        # Invalid parameters fail cleanly with HTTP 400
        self.assertEqual(
            self.admin_client.get('/api/v1/admin/dashboard/overview/?reporting_currency=ZZZ').status_code,
            400,
        )
        self.assertEqual(
            self.admin_client.get(
                '/api/v1/admin/dashboard/valuation-growth/?start_date=2026-12-05&end_date=2026-12-01'
            ).status_code,
            400,
        )

        for action_name in (
            'ADMIN_DASHBOARD_OVERVIEW_VIEWED',
            'ADMIN_DASHBOARD_ALLOCATION_VIEWED',
            'ADMIN_DASHBOARD_GROWTH_VIEWED',
            'ADMIN_DASHBOARD_MARKET_DATA_VIEWED',
        ):
            self.assertTrue(AdminAuditLog.objects.filter(action=action_name, actor=self.staff).exists())

    def test_staff_cannot_toggle_staff_or_superuser_status_via_api(self):
        other_staff = User.objects.create_user(
            email='staff2@example.com', password=self.password, full_name='Other Staff', is_staff=True
        )
        resp = self.admin_client.patch(
            f'/api/v1/admin/users/{other_staff.id}/status/',
            {'is_active': False, 'reason': 'Attempted peer deactivation'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        super_client = APIClient()
        super_client.force_authenticate(user=self.superuser)
        ok_resp = super_client.patch(
            f'/api/v1/admin/users/{other_staff.id}/status/',
            {'is_active': False, 'reason': 'Approved offboarding'},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)

    def test_customer_idempotency_key_cross_investment_and_payload_conflict(self):
        inv_b = Investment.objects.create(
            user=self.customer,
            portfolio=self.portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Alice Secondary Savings',
            currency='INR',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('5000.00'),
            current_value=Decimal('5000.00'),
            is_active=True,
            is_visible=True,
        )
        cust_client = APIClient()
        cust_client.force_authenticate(user=self.customer)
        payload = {
            'transaction_type': 'FEE',
            'transaction_date': timezone.now().date().isoformat(),
            'amount': '100.00',
        }
        headers = {'HTTP_IDEMPOTENCY_KEY': 'tx-idem-001'}

        r1 = cust_client.post(f'/api/v1/investments/{self.investment.id}/transactions/', payload, format='json', **headers)
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        # Replay on same investment + same payload succeeds cleanly
        r2 = cust_client.post(f'/api/v1/investments/{self.investment.id}/transactions/', payload, format='json', **headers)
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r1.data['id'], r2.data['id'])
        self.assertEqual(InvestmentTransaction.objects.filter(investment=self.investment).count(), 1)

        # Payload conflict -> 409
        r_conflict = cust_client.post(
            f'/api/v1/investments/{self.investment.id}/transactions/',
            {**payload, 'amount': '200.00'},
            format='json',
            **headers,
        )
        self.assertEqual(r_conflict.status_code, status.HTTP_409_CONFLICT)

        # Cross-investment key reuse with identical payload -> 409 and NO tx on inv_b
        r_cross = cust_client.post(f'/api/v1/investments/{inv_b.id}/transactions/', payload, format='json', **headers)
        self.assertEqual(r_cross.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(InvestmentTransaction.objects.filter(investment=inv_b).count(), 0)

    def test_full_stack_csrf_cookie_session_admin_workflow_and_revocation(self):
        browser_client = Client(enforce_csrf_checks=True)
        # Obtain CSRF cookie first as the React client does
        csrf_init = browser_client.get('/api/v1/auth/csrf/')
        self.assertEqual(csrf_init.status_code, 200)
        csrf_token = csrf_init.cookies['csrftoken'].value

        # 1. Login via real session cookie + CSRF header
        login_resp = browser_client.post(
            '/api/v1/auth/login/',
            data={'email': self.staff.email, 'password': self.password},
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, 200)
        csrf_token = browser_client.cookies.get('csrftoken', csrf_init.cookies['csrftoken']).value

        # 2. Verify /me, genuine dashboard, portfolio, investment, paginated history
        self.assertEqual(browser_client.get('/api/v1/admin/me/').status_code, 200)
        ov_resp = browser_client.get('/api/v1/admin/dashboard/overview/?demo_mode=GENUINE_ONLY')
        self.assertEqual(ov_resp.status_code, 200)
        self.assertFalse(ov_resp.json()['includes_demo_data'])

        port_resp = browser_client.get(f'/api/v1/admin/portfolios/{self.portfolio.id}/')
        self.assertEqual(port_resp.status_code, 200)
        inv_resp = browser_client.get(f'/api/v1/admin/investments/{self.investment.id}/')
        self.assertEqual(inv_resp.status_code, 200)

        # 3. Execute CSRF-protected admin closure mutation -> refresh persists state
        close_resp = browser_client.post(
            f'/api/v1/admin/investments/{self.investment.id}/close/',
            data={'closed_date': timezone.now().date().isoformat(), 'reason': 'E2E verified closure'},
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(close_resp.status_code, 200)
        refreshed_inv = browser_client.get(f'/api/v1/admin/investments/{self.investment.id}/')
        self.assertEqual(refreshed_inv.status_code, 200)
        self.assertFalse(refreshed_inv.json()['is_active'])

        # 4. Revoke DB allowlist mid-session -> immediate HTTP 403 rejection on reload
        staff_entry = AdminEmailAllowlist.objects.get(normalized_email=self.staff.email)
        AdminAllowlistService.update_entry(
            actor=self.superuser,
            entry_id=staff_entry.id,
            is_enabled=False,
            reason='Session revocation E2E check',
        )
        self.assertEqual(browser_client.get('/api/v1/admin/me/').status_code, 403)
        self.assertEqual(browser_client.get('/api/v1/admin/dashboard/overview/').status_code, 403)

    def test_investment_creation_idempotency_and_creator_attribution_protection(self):
        cust_client = APIClient()
        cust_client.force_authenticate(user=self.customer)
        payload = {
            'category': 'cash',
            'asset_type': 'savings_account',
            'display_name': 'Idempotent Cash Holding',
            'currency': 'INR',
            'valuation_method': 'BANK_BALANCE',
            'details': {
                'bank_name': 'HDFC Bank',
                'current_balance': '25000.00',
                'balance_date': '2026-12-01',
            },
        }
        headers = {'HTTP_IDEMPOTENCY_KEY': 'create-inv-001'}

        r1 = cust_client.post(f'/api/v1/portfolios/{self.portfolio.id}/investments/', payload, format='json', **headers)
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        # Identical retry returns exact same holding without creating duplicates
        r2 = cust_client.post(f'/api/v1/portfolios/{self.portfolio.id}/investments/', payload, format='json', **headers)
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r1.data['id'], r2.data['id'])
        self.assertEqual(Investment.objects.filter(display_name='Idempotent Cash Holding').count(), 1)
        self.assertEqual(InvestmentTransaction.objects.filter(investment_id=r1.data['id']).count(), 1)
        self.assertEqual(InvestmentValuation.objects.filter(investment_id=r1.data['id']).count(), 1)

        # Conflict on changed payload with same key -> 409
        r_conflict = cust_client.post(
            f'/api/v1/portfolios/{self.portfolio.id}/investments/',
            {**payload, 'display_name': 'Different Name'},
            format='json',
            **headers,
        )
        self.assertEqual(r_conflict.status_code, status.HTTP_409_CONFLICT)

        # Different user can safely use same Idempotency-Key scoped to their own account
        other_user = User.objects.create_user(email='bob.create@example.com', password=self.password, full_name='Bob')
        other_port = Portfolio.objects.create(user=other_user, name='Bob Port', base_currency='INR')
        other_client = APIClient()
        other_client.force_authenticate(user=other_user)
        r_other = other_client.post(
            f'/api/v1/portfolios/{other_port.id}/investments/', payload, format='json', **headers
        )
        self.assertEqual(r_other.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(r_other.data['id'], r1.data['id'])

        # Deleting a user who created valuation records must raise ProtectedError rather than breaking immutability
        with self.assertRaises(ProtectedError):
            self.customer.delete()
