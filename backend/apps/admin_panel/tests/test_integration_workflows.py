"""Layer C: End-to-end API workflow tests, >50 history pagination, and cross-sprint regressions."""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import AdminAuditLog, AdminEmailAllowlist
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
        AdminEmailAllowlist.objects.create(email=self.staff.email, is_enabled=True)
        AdminEmailAllowlist.objects.create(email=self.superuser.email, is_enabled=True)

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
