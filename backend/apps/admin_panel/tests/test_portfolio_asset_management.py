"""Comprehensive regression tests for Sprint 3 Admin Portfolio & Asset Management."""
from datetime import date
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import AdminAuditLog
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.asset_detail_mapper import resolve_acquisition_date
from apps.admin_panel.services.audit_service import AdminAuditService
from apps.analytics.models.fx import FXRate
from apps.assets.models.details import (
    CashAccountDetail,
    CryptoDetail,
    DepositDetail,
    EquityDetail,
    GoldDetail,
    MutualFundDetail,
    RealEstateDetail,
)
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import User


@override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com,super@example.com')
class AdminPortfolioAssetManagementTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.password = 'StrongPass123!'
        self.staff = User.objects.create_user(
            email='staff@example.com',
            password=self.password,
            full_name='Staff Admin',
            is_staff=True,
        )
        self.superuser = User.objects.create_superuser(
            email='super@example.com',
            password=self.password,
            full_name='Super Admin',
        )
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)
        AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=True)

        now_verified = timezone.now()
        self.alice = User.objects.create_user(
            email='alice@example.com',
            password=self.password,
            full_name='Alice Owner',
            email_verified_at=now_verified,
        )
        self.bob = User.objects.create_user(
            email='bob@example.com',
            password=self.password,
            full_name='Bob Owner',
            email_verified_at=now_verified,
            is_active=False,
        )

        # FX rate USD -> INR = 84 in default DB aligned with market calendar (Asia/Kolkata)
        eff_date = timezone.now().astimezone(ZoneInfo('Asia/Kolkata')).date()
        FXRate.objects.create(
            base_currency='USD',
            quote_currency='INR',
            rate=Decimal('84.000000'),
            effective_date=eff_date,
        )

        # Alice portfolios
        self.p_alpha = Portfolio.objects.create(
            user=self.alice,
            name='Alice Growth',
            description='Core equity and global holdings',
            base_currency='INR',
        )
        self.p_empty = Portfolio.objects.create(
            user=self.alice,
            name='Alice Empty',
            base_currency='USD',
        )
        # Bob portfolio (inactive owner, unmapped CHF)
        self.p_bob = Portfolio.objects.create(
            user=self.bob,
            name='Bob Wealth',
            base_currency='INR',
        )

        # Investments across all 7 categories
        self.inv_eq = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alpha,
            category=AssetCategory.EQUITY,
            asset_type='listed_stock',
            display_name='TCS Equity',
            currency='INR',
            valuation_method='MARKET_PRICE',
            initial_value=Decimal('100000.0000'),
            current_value=Decimal('120000.0000'),
            is_active=True,
            is_visible=True,
        )
        EquityDetail.objects.create(
            investment=self.inv_eq,
            company_name='Tata Consultancy Services',
            symbol='TCS',
            exchange='NSE',
            quantity=Decimal('30.0000'),
            average_buy_price=Decimal('3333.3300'),
            purchase_date=date(2024, 3, 15),
        )
        InvestmentTransaction.objects.create(
            investment=self.inv_eq,
            portfolio=self.p_alpha,
            user=self.alice,
            transaction_type='BUY',
            transaction_date=date(2024, 3, 15),
            units=Decimal('30.0000'),
            price_per_unit=Decimal('3333.3300'),
            amount=Decimal('100000.0000'),
            gross_amount=Decimal('100000.0000'),
            currency='INR',
        )
        InvestmentValuation.objects.create(
            investment=self.inv_eq,
            valuation_date=date(2026, 12, 1),
            amount=Decimal('120000.0000'),
            currency='INR',
            valuation_method='MARKET_PRICE',
            source='MARKET_FEED',
        )

        # Foreign USD holding inside INR portfolio (1000 * 84 = 84000 INR)
        self.inv_crypto = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alpha,
            category=AssetCategory.CRYPTO,
            asset_type='cryptocurrency',
            display_name='Bitcoin Bag',
            currency='USD',
            valuation_method='MARKET_PRICE',
            initial_value=Decimal('800.0000'),
            current_value=Decimal('1000.0000'),
            is_active=True,
            is_visible=True,
        )
        CryptoDetail.objects.create(
            investment=self.inv_crypto,
            token_name='Bitcoin',
            symbol='BTC',
            network='Bitcoin',
            contract_address='0xCONTRACTSECRET1234',
            quantity=Decimal('0.02000000'),
            purchase_price_per_token=Decimal('40000.0000'),
            purchase_date=date(2025, 1, 10),
            transaction_hash='0xTXHASHSECRET9876',
        )

        # Sensitive detail models: Deposit, MutualFund, RealEstate, Cash, Gold
        self.inv_fd = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alpha,
            category=AssetCategory.FIXED_INCOME,
            asset_type='fixed_deposit',
            display_name='SBI Fixed Deposit',
            currency='INR',
            valuation_method='CONTRACTUAL',
            initial_value=Decimal('50000.0000'),
            current_value=Decimal('53000.0000'),
            is_active=True,
            is_visible=True,
        )
        DepositDetail.objects.create(
            investment=self.inv_fd,
            institution_name='State Bank of India',
            deposit_type='FIXED_DEPOSIT',
            deposit_number='FD9988776655',
            principal_amount=Decimal('50000.0000'),
            start_date=date(2023, 6, 1),
            tenure_value=Decimal('3.00'),
            tenure_unit='YEARS',
            interest_rate_pct=Decimal('7.10'),
        )

        self.inv_mf = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alpha,
            category=AssetCategory.MUTUAL_FUNDS,
            asset_type='mutual_fund',
            display_name='Parag Parikh Flexi Cap',
            currency='INR',
            valuation_method='NAV',
            initial_value=Decimal('40000.0000'),
            current_value=Decimal('45000.0000'),
            is_active=True,
            is_visible=True,
        )
        MutualFundDetail.objects.create(
            investment=self.inv_mf,
            amc_name='PPFAS',
            scheme_name='Parag Parikh Flexi Cap Direct Growth',
            folio_number='FOLIO123456789',
            units=Decimal('500.0000'),
            average_purchase_nav=Decimal('80.0000'),
            purchase_date=date(2023, 11, 20),
        )

        self.inv_re = Investment.objects.create(
            user=self.alice,
            portfolio=self.p_alpha,
            category=AssetCategory.REAL_ESTATE,
            asset_type='residential_property',
            display_name='Pune Flat',
            currency='INR',
            valuation_method='APPRAISAL',
            initial_value=Decimal('1000000.0000'),
            current_value=Decimal('1200000.0000'),
            is_active=False,
            is_visible=True,
            closed_date=date(2026, 2, 1),
            closure_reason='Sold property',
        )
        RealEstateDetail.objects.create(
            investment=self.inv_re,
            property_name='Skyline Residency 402',
            property_type='RESIDENTIAL',
            state='Maharashtra',
            city='Pune',
            survey_or_plot_number='PLOT-SECRET-8821',
            address_line='402 Private Street Secret Line',
            purchase_price=Decimal('1000000.0000'),
            acquisition_date=date(2020, 5, 5),
        )

        self.inv_cash = Investment.objects.create(
            user=self.bob,
            portfolio=self.p_bob,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Swiss Cash Account',
            currency='CHF',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('5000.0000'),
            current_value=Decimal('5000.0000'),
            is_active=True,
            is_visible=True,
        )
        CashAccountDetail.objects.create(
            investment=self.inv_cash,
            bank_name='UBS',
            account_type='SAVINGS',
            masked_account_number='****4321',
            current_balance=Decimal('5000.0000'),
            balance_date=date(2025, 4, 1),
        )

        # Gold with NO acquisition date anywhere (no detail, no universal field)
        self.inv_gold_nodate = Investment.objects.create(
            user=self.bob,
            portfolio=self.p_bob,
            category=AssetCategory.GOLD,
            asset_type='physical_gold',
            display_name='Gold Coin Unknown Date',
            currency='INR',
            valuation_method='MANUAL',
            initial_value=Decimal('25000.0000'),
            current_value=Decimal('30000.0000'),
            is_active=True,
            is_visible=True,
        )

        for seeded_inv, val_dt in (
            (self.inv_crypto, date(2026, 12, 1)),
            (self.inv_fd, date(2026, 12, 1)),
            (self.inv_mf, date(2026, 12, 1)),
            (self.inv_re, date(2026, 2, 1)),
            (self.inv_cash, date(2026, 12, 1)),
            (self.inv_gold_nodate, date(2026, 12, 1)),
        ):
            InvestmentValuation.objects.create(
                investment=seeded_inv,
                valuation_date=val_dt,
                amount=seeded_inv.current_value,
                currency=seeded_inv.currency,
                valuation_method=seeded_inv.valuation_method,
                source='MANUAL',
            )

        self.admin_client = APIClient()
        self.admin_client.force_authenticate(user=self.staff)

    def test_admin_auth_boundaries_and_cache_headers(self):
        cust_client = APIClient()
        cust_client.force_authenticate(user=self.alice)

        for method, path in (
            ('get', '/api/v1/admin/portfolios/'),
            ('get', f'/api/v1/admin/portfolios/{self.p_alpha.id}/'),
            ('post', f'/api/v1/admin/portfolios/{self.p_alpha.id}/archive/'),
            ('get', '/api/v1/admin/investments/'),
            ('get', f'/api/v1/admin/investments/{self.inv_eq.id}/'),
            ('post', f'/api/v1/admin/investments/{self.inv_eq.id}/hide/'),
        ):
            resp = getattr(cust_client, method)(path, {'reason': 'Nope'}, format='json')
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(resp.data['detail'], 'Administrator access is not permitted.')
            self.assertEqual(resp['Cache-Control'], 'private, no-store')

        # Anonymous -> 401
        self.assertEqual(APIClient().get('/api/v1/admin/portfolios/').status_code, status.HTTP_401_UNAUTHORIZED)

    def test_portfolio_listing_global_sorting_pagination_and_detail_multi_currency(self):
        # Global SQL sort by valuation & investment_count across pages
        resp = self.admin_client.get('/api/v1/admin/portfolios/?page=1&page_size=2&ordering=-investment_count')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp['Cache-Control'], 'private, no-store')
        self.assertEqual(resp.data['count'], 3)
        self.assertEqual(resp.data['results'][0]['id'], str(self.p_alpha.id))
        self.assertEqual(resp.data['results'][0]['total_investment_count'], 5)
        self.assertEqual(resp.data['results'][0]['active_investment_count'], 4)
        self.assertEqual(resp.data['results'][0]['closed_investment_count'], 1)

        # Page 2 gets the remaining portfolio
        p2 = self.admin_client.get('/api/v1/admin/portfolios/?page=2&page_size=2&ordering=-investment_count')
        self.assertEqual(p2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(p2.data['results']), 1)

        # Search by customer email and inactive owner's portfolio still inspectable
        bob_list = self.admin_client.get('/api/v1/admin/portfolios/?search=bob@example.com')
        self.assertEqual(bob_list.data['count'], 1)
        self.assertEqual(bob_list.data['results'][0]['id'], str(self.p_bob.id))

        # Detail for Alice Alpha: 120,000 + 84,000 + 53,000 + 45,000 = 302,000.00 active, 1,200,000.00 closed
        detail = self.admin_client.get(f'/api/v1/admin/portfolios/{self.p_alpha.id}/')
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        fs = detail.data['financial_summary']
        self.assertEqual(fs['active_valuation'], '302000.00')
        self.assertEqual(fs['closed_valuation'], '1200000.00')
        self.assertEqual(fs['total_current_valuation'], '1502000.00')
        self.assertEqual(fs['valuation_status'], 'COMPLETE')

        # Detail for Bob (unconverted CHF + INR gold)
        bob_detail = self.admin_client.get(f'/api/v1/admin/portfolios/{self.p_bob.id}/')
        self.assertEqual(bob_detail.status_code, status.HTTP_200_OK)
        bfs = bob_detail.data['financial_summary']
        self.assertEqual(bfs['valuation_status'], 'PARTIAL_FX')
        self.assertEqual(bfs['missing_fx_currencies'], ['CHF'])
        self.assertEqual(bfs['unconverted_currency_totals'][0]['currency'], 'CHF')
        self.assertEqual(bfs['unconverted_currency_totals'][0]['total_amount'], '5000.00')

        # Empty portfolio
        empty_detail = self.admin_client.get(f'/api/v1/admin/portfolios/{self.p_empty.id}/')
        self.assertEqual(empty_detail.data['financial_summary']['valuation_status'], 'NO_HOLDINGS')

        # Read audit emitted without fail
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.staff,
                action='ADMIN_PORTFOLIO_DETAIL_VIEWED',
                target_id=str(self.p_alpha.id),
            ).exists()
        )

    def test_portfolio_archive_restore_and_customer_immutability_enforcement(self):
        # Empty reason rejected
        self.assertEqual(
            self.admin_client.post(f'/api/v1/admin/portfolios/{self.p_alpha.id}/archive/', {'reason': '  '}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Archive succeeds and creates audit log
        arch = self.admin_client.post(
            f'/api/v1/admin/portfolios/{self.p_alpha.id}/archive/',
            {'reason': 'Compliance suspension'},
            format='json',
        )
        self.assertEqual(arch.status_code, status.HTTP_200_OK)
        self.p_alpha.refresh_from_db()
        self.assertTrue(self.p_alpha.is_archived)
        self.assertEqual(Investment.objects.filter(portfolio=self.p_alpha).count(), 5)
        self.assertEqual(InvestmentTransaction.objects.filter(portfolio=self.p_alpha).count(), 1)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.staff,
                action='PORTFOLIO_ARCHIVED',
                target_type='Portfolio',
                target_id=str(self.p_alpha.id),
            ).exists()
        )

        # Already archived -> 400
        self.assertEqual(
            self.admin_client.post(f'/api/v1/admin/portfolios/{self.p_alpha.id}/archive/', {'reason': 'Twice'}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Customer-facing APIs exclude archived portfolio by default and block all mutations
        alice_client = APIClient()
        alice_client.force_authenticate(user=self.alice)
        list_resp = alice_client.get('/api/v1/portfolios/')
        self.assertNotIn(str(self.p_alpha.id), [p['id'] for p in list_resp.data])

        # Customer cannot update or delete archived portfolio, nor add/modify holdings/transactions/valuations
        self.assertEqual(
            alice_client.patch(f'/api/v1/portfolios/{self.p_alpha.id}/', {'name': 'Hacked'}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            alice_client.delete(f'/api/v1/portfolios/{self.p_alpha.id}/').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            alice_client.post(
                f'/api/v1/portfolios/{self.p_alpha.id}/investments/',
                {'category': 'cash', 'asset_type': 'cash_in_hand', 'display_name': 'Blocked Cash', 'currency': 'INR', 'initial_value': '100', 'current_value': '100'},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            alice_client.patch(f'/api/v1/investments/{self.inv_eq.id}/', {'notes': 'Blocked'}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            alice_client.post(
                f'/api/v1/investments/{self.inv_eq.id}/valuations/',
                {'amount': '130000', 'valuation_date': '2026-12-02'},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Dashboard overview excludes archived portfolio from active counts/totals
        dash = alice_client.get('/api/v1/dashboard/overview/')
        self.assertEqual(dash.status_code, status.HTTP_200_OK)
        self.assertEqual(dash.data['portfolio_count'], 1)  # only p_empty

        # Restore portfolio succeeds cleanly
        rest = self.admin_client.post(
            f'/api/v1/admin/portfolios/{self.p_alpha.id}/restore/',
            {'reason': 'Review completed'},
            format='json',
        )
        self.assertEqual(rest.status_code, status.HTTP_200_OK)
        self.p_alpha.refresh_from_db()
        self.assertFalse(self.p_alpha.is_archived)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.staff,
                action='PORTFOLIO_RESTORED',
                target_id=str(self.p_alpha.id),
            ).exists()
        )

    def test_investment_listing_acquisition_date_normalization_and_detail_masking(self):
        # Acquisition date precedence: detail date vs None (not created_at), SQL sorting across all 7 categories
        self.assertEqual(resolve_acquisition_date(self.inv_eq), date(2024, 3, 15))
        self.assertEqual(resolve_acquisition_date(self.inv_fd), date(2023, 6, 1))
        self.assertEqual(resolve_acquisition_date(self.inv_re), date(2020, 5, 5))
        self.assertIsNone(resolve_acquisition_date(self.inv_gold_nodate))

        # Explicit universal date takes precedence when present
        self.inv_eq.acquisition_date = date(2024, 1, 1)
        self.inv_eq.save(update_fields=['acquisition_date'])
        self.assertEqual(resolve_acquisition_date(self.inv_eq), date(2024, 1, 1))

        inv_list = self.admin_client.get('/api/v1/admin/investments/?ordering=acquisition_date&page_size=10')
        self.assertEqual(inv_list.status_code, status.HTTP_200_OK)
        self.assertEqual(inv_list.data['count'], 7)
        # Earliest acquisition_date first (2020-05-05 Real Estate), None last (Gold Coin)
        self.assertEqual(inv_list.data['results'][0]['id'], str(self.inv_re.id))
        self.assertIsNone(inv_list.data['results'][-1]['acquisition_date'])

        # Sensitive field masking in detail views
        for inv, leaked_tokens, masked_checks in (
            (self.inv_fd, ['FD9988776655'], ['6655']),
            (self.inv_mf, ['FOLIO123456789'], ['6789']),
            (self.inv_re, ['402 Private Street Secret Line', 'PLOT-SECRET-8821'], ['8821']),
            (self.inv_crypto, ['0xTXHASHSECRET9876', '0xCONTRACTSECRET1234'], ['9876', '1234']),
        ):
            d_resp = self.admin_client.get(f'/api/v1/admin/investments/{inv.id}/')
            self.assertEqual(d_resp.status_code, status.HTTP_200_OK)
            raw_json = str(d_resp.data['asset_details'])
            for secret in leaked_tokens:
                self.assertNotIn(secret, raw_json)
            for tail in masked_checks:
                self.assertIn(tail, raw_json)

        # Gold with GoldDetail vs missing history checks
        GoldDetail.objects.create(
            investment=self.inv_gold_nodate,
            item_name='24K Bar',
            gold_type='PHYSICAL',
            purchase_price=Decimal('25000.0000'),
            purchase_date=date(2022, 8, 12),
        )
        self.inv_gold_nodate.refresh_from_db()
        self.assertEqual(resolve_acquisition_date(self.inv_gold_nodate), date(2022, 8, 12))

    def test_investment_lifecycle_close_reopen_and_validation_rules(self):
        # Cannot close with closure date before acquisition date (2024-03-15)
        bad_date_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.inv_eq.id}/close/',
            {'closed_date': '2024-01-01', 'reason': 'Backdated'},
            format='json',
        )
        self.assertEqual(bad_date_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Cannot pass extra financial fields (PATCH/POST immutability)
        extra_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.inv_eq.id}/close/',
            {'closed_date': '2026-12-01', 'reason': 'Valid close', 'current_value': '0'},
            format='json',
        )
        self.assertEqual(extra_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Close investment cleanly
        close_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.inv_eq.id}/close/',
            {'closed_date': '2026-12-01', 'reason': 'Position exited cleanly'},
            format='json',
        )
        self.assertEqual(close_resp.status_code, status.HTTP_200_OK)
        self.inv_eq.refresh_from_db()
        self.assertFalse(self.inv_eq.is_active)
        self.assertTrue(self.inv_eq.is_visible)  # closing must NOT auto-hide
        self.assertEqual(self.inv_eq.closed_date, date(2026, 12, 1))
        self.assertEqual(self.inv_eq.transactions.count(), 1)
        self.assertEqual(self.inv_eq.valuations.count(), 1)

        # Cannot close already closed
        self.assertEqual(
            self.admin_client.post(
                f'/api/v1/admin/investments/{self.inv_eq.id}/close/',
                {'closed_date': '2026-12-01', 'reason': 'Again'},
                format='json',
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Reopen restores active & clears current closure fields while preserving history in audit log
        reopen_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.inv_eq.id}/reopen/',
            {'reason': 'Settled wrongly'},
            format='json',
        )
        self.assertEqual(reopen_resp.status_code, status.HTTP_200_OK)
        self.inv_eq.refresh_from_db()
        self.assertTrue(self.inv_eq.is_active)
        self.assertIsNone(self.inv_eq.closed_date)
        self.assertIsNone(self.inv_eq.closure_reason)
        reopen_log = AdminAuditLog.objects.get(action='INVESTMENT_REOPENED', target_id=str(self.inv_eq.id))
        self.assertEqual(reopen_log.changes['before']['closed_date'], '2026-12-01')
        self.assertEqual(reopen_log.changes['before']['closure_reason'], 'Position exited cleanly')

        # Model clean() consistency guard
        self.inv_eq.closed_date = date(2026, 12, 1)
        with self.assertRaises(ValidationError):
            self.inv_eq.full_clean()

        # Audit rollback safety
        with patch.object(AdminAuditService, 'log_action', side_effect=RuntimeError('Audit write failure')):
            with self.assertRaises(RuntimeError):
                self.admin_client.post(
                    f'/api/v1/admin/investments/{self.inv_eq.id}/close/',
                    {'closed_date': '2026-12-01', 'reason': 'Rollback check'},
                    format='json',
                )
        self.inv_eq.refresh_from_db()
        self.assertTrue(self.inv_eq.is_active)

    def test_visibility_controls_enforce_customer_exclusion_and_preserve_admin_history(self):
        # Hide active TCS Equity (120,000 INR) -> dashboard/allocation/lists must exclude it
        hide_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.inv_eq.id}/hide/',
            {'reason': 'Regulatory audit hold'},
            format='json',
        )
        self.assertEqual(hide_resp.status_code, status.HTTP_200_OK)
        self.inv_eq.refresh_from_db()
        self.assertFalse(self.inv_eq.is_visible)
        self.assertTrue(self.inv_eq.is_active)  # independent of lifecycle

        alice_client = APIClient()
        alice_client.force_authenticate(user=self.alice)

        # Excluded from customer holdings list, detail, transactions, valuations
        cust_list = alice_client.get('/api/v1/investments/?include_archived=true')
        self.assertNotIn(str(self.inv_eq.id), [item['id'] for item in cust_list.data])
        self.assertEqual(alice_client.get(f'/api/v1/investments/{self.inv_eq.id}/').status_code, 404)
        self.assertEqual(alice_client.get(f'/api/v1/investments/{self.inv_eq.id}/transactions/').status_code, 404)
        self.assertEqual(alice_client.get(f'/api/v1/investments/{self.inv_eq.id}/valuations/').status_code, 404)

        # Excluded from customer dashboard totals, allocation, holdings, recent activity, analytics
        dash_over = alice_client.get('/api/v1/dashboard/overview/')
        inr_summary = dash_over.data['totals_by_currency']['INR']
        # Only FD (53,000) + MF (45,000) = 98,000 (TCS 120,000 excluded!)
        self.assertEqual(Decimal(inr_summary['total_current_value']), Decimal('98000.00'))

        dash_holdings = alice_client.get('/api/v1/dashboard/holdings/')
        self.assertNotIn(str(self.inv_eq.id), [h['id'] for h in dash_holdings.data['results']])

        dash_alloc = alice_client.get('/api/v1/dashboard/allocation/')
        self.assertEqual(dash_alloc.status_code, 200)
        self.assertEqual(Decimal(dash_alloc.data['denominator_value']), Decimal('98000.00'))

        dash_act = alice_client.get('/api/v1/dashboard/recent-activity/')
        self.assertEqual(dash_act.status_code, 200)
        self.assertNotIn(str(self.inv_eq.id), [t['investment_id'] for t in dash_act.data])

        self.assertEqual(
            alice_client.get(f'/api/v1/analytics/investments/{self.inv_eq.id}/performance/').status_code,
            404,
        )

        # Admin still sees hidden investment + hidden count on portfolio
        admin_inv = self.admin_client.get(f'/api/v1/admin/investments/{self.inv_eq.id}/')
        self.assertEqual(admin_inv.status_code, 200)
        self.assertFalse(admin_inv.data['is_visible'])

        # Restoring visibility on closed inv_re must NOT reopen inv_re
        self.assertEqual(
            self.admin_client.post(f'/api/v1/admin/investments/{self.inv_re.id}/hide/', {'reason': 'Hide closed'}, format='json').status_code,
            200,
        )
        self.assertEqual(
            self.admin_client.post(f'/api/v1/admin/investments/{self.inv_re.id}/restore-visibility/', {'reason': 'Restore closed'}, format='json').status_code,
            200,
        )
        self.inv_re.refresh_from_db()
        self.assertTrue(self.inv_re.is_visible)
        self.assertFalse(self.inv_re.is_active)  # stays closed!

        # Restore TCS Equity visibility
        rest_resp = self.admin_client.post(
            f'/api/v1/admin/investments/{self.inv_eq.id}/restore-visibility/',
            {'reason': 'Audit cleared'},
            format='json',
        )
        self.assertEqual(rest_resp.status_code, 200)
        self.assertEqual(alice_client.get(f'/api/v1/investments/{self.inv_eq.id}/').status_code, 200)

    def test_asset_breakdown_groups_assets_and_exposes_user_holders(self):
        # Give Bob a Bitcoin holding too so BTC aggregates across both Alice and Bob
        bob_btc = Investment.objects.create(
            user=self.bob,
            portfolio=self.p_bob,
            category=AssetCategory.CRYPTO,
            asset_type='cryptocurrency',
            display_name='Bob Bitcoin',
            currency='USD',
            valuation_method='MARKET_PRICE',
            initial_value=Decimal('1500.0000'),
            current_value=Decimal('2000.0000'),
            is_active=True,
            is_visible=True,
        )
        CryptoDetail.objects.create(
            investment=bob_btc,
            token_name='Bitcoin',
            symbol='BTC',
            network='Bitcoin',
            quantity=Decimal('0.03000000'),
            purchase_price_per_token=Decimal('50000.0000'),
            purchase_date=date(2025, 2, 1),
        )

        # Unauthenticated or customer caller rejected
        anon_resp = APIClient().get('/api/v1/admin/assets/summary/')
        self.assertEqual(anon_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        cust_client = APIClient()
        cust_client.force_authenticate(user=self.alice)
        self.assertEqual(cust_client.get('/api/v1/admin/assets/summary/').status_code, status.HTTP_403_FORBIDDEN)

        # Filter to crypto -> single BTC group holding 0.05 BTC across 2 users (Bob 66.67%, Alice 33.33%)
        resp = self.admin_client.get('/api/v1/admin/assets/summary/?category=crypto&reporting_currency=INR')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 1)
        btc = resp.data['results'][0]
        self.assertEqual(btc['asset_label'], 'BTC — Bitcoin')
        self.assertEqual(btc['holder_count'], 2)
        self.assertEqual(btc['holding_count'], 2)
        self.assertEqual(btc['total_quantity'], '0.05')
        self.assertEqual(btc['unit_label'], 'BTC')
        # Bob 2000*84=168000, Alice 1000*84=84000 => 252000 INR total
        self.assertEqual(Decimal(btc['total_current_value']), Decimal('252000.00'))
        self.assertEqual(btc['holders'][0]['user']['email'], 'bob@example.com')
        self.assertEqual(btc['holders'][0]['share_percentage'], '66.67')
        self.assertEqual(btc['holders'][1]['user']['email'], 'alice@example.com')
        self.assertEqual(btc['holders'][1]['share_percentage'], '33.33')

        # Searching by user email narrows to that specific user's holdings across assets
        bob_search = self.admin_client.get('/api/v1/admin/assets/summary/?search=bob@example.com')
        self.assertEqual(bob_search.status_code, status.HTTP_200_OK)
        for grp in bob_search.data['results']:
            self.assertTrue(all(h['user']['email'] == 'bob@example.com' for h in grp['holders']))

        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.staff,
                action='ADMIN_ASSET_BREAKDOWN_VIEWED',
            ).exists()
        )
