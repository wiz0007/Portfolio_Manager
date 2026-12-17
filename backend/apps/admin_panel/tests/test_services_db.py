"""Layer B: Database-backed service tests for Sprint 1-3 ORM sorting, FX, activity, and rollbacks."""
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.admin_panel.models import AdminAuditLog, AdminLoginRateLimit
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.asset_detail_mapper import resolve_acquisition_date
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService
from apps.admin_panel.services.portfolio_asset_service import AdminPortfolioAssetService
from apps.admin_panel.services.user_management_service import AdminUserManagementService
from apps.analytics.models.fx import FXRate
from apps.analytics.services.admin_analytics_service import AdminAnalyticsService
from apps.assets.api.v1.serializers.investment import InvestmentUpdateSerializer
from apps.assets.models.details import BondDetail, CashAccountDetail, DepositDetail, EquityDetail
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.market_data.models import AssetClass, Instrument
from apps.portfolios.models import Portfolio
from apps.users.models import SharedRateLimit, User
from apps.users.services.password_reset import PasswordResetService
from apps.users.services.rate_limit import check_atomic_rate_limit
from apps.valuation.services.valuation_orchestrator import ValuationOrchestrator


@override_settings(ADMIN_ALLOWED_EMAILS='staff@example.com,super@example.com')
class AdminServiceDatabaseTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        now = timezone.now()
        self.staff = User.objects.create_user(
            email='staff@example.com',
            password='StrongPass123!',
            full_name='Staff Admin',
            is_staff=True,
            email_verified_at=now,
        )
        self.superuser = User.objects.create_superuser(
            email='super@example.com',
            password='StrongPass123!',
            full_name='Super Admin',
        )
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)
        AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=True)

        self.customer = User.objects.create_user(
            email='cust@example.com',
            password='StrongPass123!',
            full_name='Cust One',
            email_verified_at=now,
        )
        self.other = User.objects.create_user(
            email='other@example.com',
            password='StrongPass123!',
            full_name='Cust Two',
            email_verified_at=now,
        )

    def test_multi_currency_global_portfolio_and_investment_sorting_and_missing_fx(self):
        today = timezone.now().astimezone(ZoneInfo('Asia/Kolkata')).date()
        # 1 USD = 85 INR; 1 EUR = 90 INR; CHF has NO FX rate
        FXRate.objects.create(base_currency='USD', quote_currency='INR', rate=Decimal('85.000000'), effective_date=today)
        FXRate.objects.create(base_currency='EUR', quote_currency='INR', rate=Decimal('90.000000'), effective_date=today)

        p_inr = Portfolio.objects.create(user=self.customer, name='INR Mid', base_currency='INR')
        p_usd = Portfolio.objects.create(user=self.customer, name='USD High', base_currency='USD')
        p_eur = Portfolio.objects.create(user=self.other, name='EUR Low', base_currency='EUR')
        p_missing = Portfolio.objects.create(user=self.other, name='CHF Missing FX', base_currency='CHF')

        # INR: 500,000 INR; USD: $10,000 (= 850,000 INR); EUR: 2,000 EUR (= 180,000 INR); CHF: 999,999 (missing FX)
        inv_inr = Investment.objects.create(
            user=self.customer, portfolio=p_inr, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='INR Stock', currency='INR',
            current_value=Decimal('500000.00'), is_active=True,
        )
        inv_usd = Investment.objects.create(
            user=self.customer, portfolio=p_usd, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='USD Stock', currency='USD',
            current_value=Decimal('10000.00'), is_active=True,
        )
        inv_eur = Investment.objects.create(
            user=self.other, portfolio=p_eur, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='EUR Stock', currency='EUR',
            current_value=Decimal('2000.00'), is_active=True,
        )
        inv_chf = Investment.objects.create(
            user=self.other, portfolio=p_missing, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='CHF Cash', currency='CHF',
            current_value=Decimal('999999.00'), is_active=True,
        )

        # Portfolio global descending sort: USD (850k INR) > INR (500k INR) > EUR (180k INR) > CHF Missing (last!)
        desc_portfolios = list(
            AdminPortfolioAssetService.get_portfolios_queryset({'ordering': '-current_valuation'})
        )
        self.assertEqual([p.id for p in desc_portfolios], [p_usd.id, p_inr.id, p_eur.id, p_missing.id])

        # Ascending sort: EUR (180k) < INR (500k) < USD (850k), and CHF missing FX STILL deterministic last!
        asc_portfolios = list(
            AdminPortfolioAssetService.get_portfolios_queryset({'ordering': 'current_valuation'})
        )
        self.assertEqual([p.id for p in asc_portfolios], [p_eur.id, p_inr.id, p_usd.id, p_missing.id])

        # Investment global sorting uses same REPORTING_CURRENCY conversion + nulls_last for missing FX
        desc_investments = list(
            AdminPortfolioAssetService.get_investments_queryset({'ordering': '-current_value'})
        )
        self.assertEqual([i.id for i in desc_investments], [inv_usd.id, inv_inr.id, inv_eur.id, inv_chf.id])

    def test_sql_and_python_acquisition_date_parity_excludes_cash_balance_date(self):
        p = Portfolio.objects.create(user=self.customer, name='Dates Portfolio', base_currency='INR')
        cash_inv = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='Cash Bucket', currency='INR',
            current_value=Decimal('10000.00'), is_active=True,
        )
        CashAccountDetail.objects.create(
            investment=cash_inv, bank_name='SBI', current_balance=Decimal('10000.00'),
            balance_date=date(2020, 1, 1),
        )
        eq_inv = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='Equity Early', currency='INR',
            current_value=Decimal('20000.00'), is_active=True,
        )
        EquityDetail.objects.create(
            investment=eq_inv, symbol='INFY', company_name='Infosys', exchange='NSE',
            quantity=Decimal('10'), average_buy_price=Decimal('1500'), purchase_date=date(2023, 5, 1),
        )
        eq_override = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='Equity Universal Override', currency='INR',
            acquisition_date=date(2021, 3, 15), current_value=Decimal('30000.00'), is_active=True,
        )
        EquityDetail.objects.create(
            investment=eq_override, symbol='TCS', company_name='TCS', exchange='NSE',
            quantity=Decimal('5'), average_buy_price=Decimal('3000'), purchase_date=date(2024, 6, 1),
        )

        qs = AdminPortfolioAssetService.get_investments_queryset({'ordering': 'acquisition_date'})
        ordered_ids = [item.id for item in qs]
        # Earliest: eq_override (2021-03-15) -> eq_inv (2023-05-01) -> cash_inv (None, sorts last despite 2020 balance_date)
        self.assertEqual(ordered_ids, [eq_override.id, eq_inv.id, cash_inv.id])
        self.assertIsNone(resolve_acquisition_date(cash_inv))
        self.assertEqual(resolve_acquisition_date(eq_override), date(2021, 3, 15))

    def test_failed_audit_persistence_rolls_back_all_mutations_atomically(self):
        p = Portfolio.objects.create(user=self.customer, name='Rollback Portfolio', base_currency='INR')
        inv = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='Rollback Cash', currency='INR',
            current_value=Decimal('5000.00'), is_active=True, is_visible=True,
        )

        before_audit_count = AdminAuditLog.objects.count()
        with patch.object(AdminAuditLog, 'save', side_effect=RuntimeError('audit failure')):
            with self.assertRaises(RuntimeError):
                AdminPortfolioAssetService.archive_portfolio(
                    actor=self.staff, portfolio_id=p.id, reason='Trigger failure'
                )
            with self.assertRaises(RuntimeError):
                AdminPortfolioAssetService.close_investment(
                    actor=self.staff, investment_id=inv.id,
                    closed_date=timezone.now().date(), reason='Trigger failure',
                )
            with self.assertRaises(RuntimeError):
                AdminUserManagementService.update_user_status(
                    actor=self.staff, target_user_id=self.customer.id,
                    is_active=False, reason='Trigger failure',
                )

        p.refresh_from_db()
        inv.refresh_from_db()
        self.customer.refresh_from_db()
        self.assertFalse(p.is_archived)
        self.assertTrue(inv.is_active)
        self.assertIsNone(inv.closed_date)
        self.assertTrue(self.customer.is_active)
        self.assertEqual(self.customer.session_version, 0)
        self.assertEqual(AdminAuditLog.objects.count(), before_audit_count)

    def test_closed_investment_lifecycle_policy_on_customer_updates_and_valuations(self):
        p = Portfolio.objects.create(user=self.customer, name='Policy Portfolio', base_currency='INR')
        inv = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='Closed Cash', currency='INR',
            current_value=Decimal('1000.00'), is_active=False, is_visible=True,
            closed_date=date(2026, 1, 10), closure_reason='Closed by admin',
        )

        # Customer serializer must reject reactivation and financial edits on closed investment
        s_reactivate = InvestmentUpdateSerializer(instance=inv, data={'is_active': True}, partial=True)
        self.assertFalse(s_reactivate.is_valid())
        self.assertIn('is_active', s_reactivate.errors)

        s_amount = InvestmentUpdateSerializer(instance=inv, data={'current_value': '9999.00'}, partial=True)
        self.assertFalse(s_amount.is_valid())

        # Customer ValuationOrchestrator with enforce_active_lifecycle=True must reject closed investment
        with self.assertRaises(ValidationError):
            ValuationOrchestrator.record_manual_valuation(
                investment=inv,
                amount=Decimal('2000.00'),
                valuation_date=timezone.now().date(),
                user=self.customer,
                enforce_active_lifecycle=True,
            )
        self.assertEqual(InvestmentValuation.objects.filter(investment=inv).count(), 0)

    def test_rate_limit_cleanup_deletes_only_expired_non_blocked_buckets(self):
        now = timezone.now()
        stale = AdminLoginRateLimit.objects.create(
            bucket_key='ip:192.0.2.10',
            bucket_type=AdminLoginRateLimit.BucketType.IP,
            attempt_count=2,
            window_started_at=now - timedelta(days=10),
            blocked_until=None,
        )
        still_blocked = AdminLoginRateLimit.objects.create(
            bucket_key='ip:192.0.2.20',
            bucket_type=AdminLoginRateLimit.BucketType.IP,
            attempt_count=0,
            window_started_at=now - timedelta(days=10),
            blocked_until=now + timedelta(minutes=5),
        )
        fresh = AdminLoginRateLimit.objects.create(
            bucket_key='ip:192.0.2.30',
            bucket_type=AdminLoginRateLimit.BucketType.IP,
            attempt_count=1,
            window_started_at=now - timedelta(minutes=2),
        )

        deleted = AdminLoginRateLimitService.cleanup_expired_buckets(now=now, retention_days=7)
        self.assertEqual(deleted, 1)
        self.assertFalse(AdminLoginRateLimit.objects.filter(pk=stale.pk).exists())
        self.assertTrue(AdminLoginRateLimit.objects.filter(pk=still_blocked.pk).exists())
        self.assertTrue(AdminLoginRateLimit.objects.filter(pk=fresh.pk).exists())

    def test_financial_ledger_queryset_and_bulk_immutability_enforced(self):
        p = Portfolio.objects.create(user=self.customer, name='Ledger Guard', base_currency='INR')
        inv = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='Guard Cash', currency='INR',
            current_value=Decimal('5000.00'), is_active=True,
        )
        tx = InvestmentTransaction.objects.create(
            investment=inv, portfolio=p, user=self.customer, transaction_type='DEPOSIT',
            transaction_date=date(2026, 1, 15), amount=Decimal('1000.0000'),
            gross_amount=Decimal('1000.0000'), currency='INR',
        )
        val = InvestmentValuation.objects.create(
            investment=inv, valuation_date=date(2026, 1, 15), amount=Decimal('5000.00'),
            currency='INR', valuation_method='BANK_BALANCE', source='MANUAL', created_by=self.customer,
        )

        with self.assertRaises(ValidationError):
            InvestmentTransaction.objects.filter(pk=tx.pk).update(amount=Decimal('1.0000'))
        with self.assertRaises(ValidationError):
            InvestmentTransaction.objects.filter(pk=tx.pk).delete()
        with self.assertRaises(ValidationError):
            InvestmentTransaction.objects.bulk_update([tx], ['amount'])
        with self.assertRaises(ValidationError):
            InvestmentTransaction.objects.bulk_create([], ignore_conflicts=True)

        with self.assertRaises(ValidationError):
            InvestmentValuation.objects.filter(pk=val.pk).update(amount=Decimal('1.00'))
        with self.assertRaises(ValidationError):
            InvestmentValuation.objects.filter(pk=val.pk).delete()
        with self.assertRaises(ValidationError):
            InvestmentValuation.objects.bulk_update([val], ['amount'])
        with self.assertRaises(ValidationError):
            InvestmentValuation.objects.bulk_create([], update_conflicts=True)

    def test_fixed_income_bond_plus_deposit_sql_and_python_acquisition_parity(self):
        p = Portfolio.objects.create(user=self.customer, name='FI Portfolio', base_currency='INR')
        inv_both = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.FIXED_INCOME,
            asset_type='bond', display_name='Bond+Deposit', currency='INR',
            current_value=Decimal('10000.00'), is_active=True,
        )
        BondDetail.objects.create(
            investment=inv_both, bond_name='Sovereign Bond', issuer_name='RBI', bond_type='GOVERNMENT',
            face_value=Decimal('1000.00'), purchase_price=Decimal('1000.00'), quantity=Decimal('10.0000'),
            coupon_rate_pct=Decimal('7.10'), purchase_date=date(2022, 5, 1), maturity_date=date(2030, 5, 1),
        )
        DepositDetail.objects.create(
            investment=inv_both, institution_name='SBI', deposit_type='FIXED_DEPOSIT',
            principal_amount=Decimal('10000.00'), start_date=date(2024, 1, 1),
            tenure_value=Decimal('5.00'), interest_rate_pct=Decimal('6.50'),
        )
        inv_dep = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.FIXED_INCOME,
            asset_type='fixed_deposit', display_name='Deposit Only', currency='INR',
            current_value=Decimal('20000.00'), is_active=True,
        )
        DepositDetail.objects.create(
            investment=inv_dep, institution_name='HDFC', deposit_type='FIXED_DEPOSIT',
            principal_amount=Decimal('20000.00'), start_date=date(2023, 3, 15),
            tenure_value=Decimal('3.00'), interest_rate_pct=Decimal('7.00'),
        )

        qs = list(AdminPortfolioAssetService.get_investments_queryset({'ordering': 'acquisition_date'}))
        self.assertEqual([item.id for item in qs], [inv_both.id, inv_dep.id])
        self.assertEqual(resolve_acquisition_date(inv_both), date(2022, 5, 1))
        self.assertEqual(resolve_acquisition_date(inv_dep), date(2023, 3, 15))

    def test_closure_date_rejects_dates_prior_to_latest_tx_or_val(self):
        p = Portfolio.objects.create(user=self.customer, name='Closure History', base_currency='INR')
        inv = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='Closure Check', currency='INR',
            current_value=Decimal('5000.00'), is_active=True,
            acquisition_date=date(2025, 1, 1),
        )
        InvestmentTransaction.objects.create(
            investment=inv, portfolio=p, user=self.customer, transaction_type='DEPOSIT',
            transaction_date=date(2026, 2, 10), amount=Decimal('500.0000'),
            gross_amount=Decimal('500.0000'), currency='INR',
        )
        InvestmentValuation.objects.create(
            investment=inv, valuation_date=date(2026, 3, 5), amount=Decimal('5500.00'),
            currency='INR', valuation_method='BANK_BALANCE', source='MANUAL', created_by=self.customer,
        )

        with self.assertRaises(ValidationError):
            AdminPortfolioAssetService.close_investment(
                actor=self.staff, investment_id=inv.id,
                closed_date=date(2026, 3, 1), reason='Before latest valuation',
            )
        with self.assertRaises(ValidationError):
            inv.assert_valid_closure_date(date(2026, 2, 5))

        res = AdminPortfolioAssetService.close_investment(
            actor=self.staff, investment_id=inv.id,
            closed_date=date(2026, 3, 5), reason='Valid closure on latest history date',
        )
        self.assertFalse(res['is_active'])

    def test_user_manager_password_policy_atomic_reset_and_shared_rate_limit(self):
        with self.assertRaises(ValidationError):
            User.objects.create_user(email='weak@example.com', password='password123', full_name='Weak')

        uid, token = PasswordResetService.generate_reset_credentials(self.customer)
        with self.assertRaises(ValidationError):
            PasswordResetService.confirm_password_reset_by_token(uid=uid, token=token, new_password='password123')

        self.customer.refresh_from_db()
        old_hash = self.customer.get_session_auth_hash()
        PasswordResetService.confirm_password_reset_by_token(
            uid=uid, token=token, new_password='VeryStrongResetPass#2026!'
        )
        self.customer.refresh_from_db()
        self.assertNotEqual(self.customer.get_session_auth_hash(), old_hash)
        self.assertTrue(self.customer.check_password('VeryStrongResetPass#2026!'))

        # Token replay must fail after password & session_version changed
        with self.assertRaises(ValidationError):
            PasswordResetService.confirm_password_reset_by_token(
                uid=uid, token=token, new_password='AnotherStrongPass#2026!'
            )

        allowed1 = check_atomic_rate_limit('test:bucket', max_requests=2, window_seconds=60, force_db=True)
        allowed2 = check_atomic_rate_limit('test:bucket', max_requests=2, window_seconds=60, force_db=True)
        blocked3 = check_atomic_rate_limit('test:bucket', max_requests=2, window_seconds=60, force_db=True)
        self.assertTrue(allowed1)
        self.assertTrue(allowed2)
        self.assertFalse(blocked3)
        self.assertEqual(SharedRateLimit.objects.get(bucket_key='test:bucket').attempt_count, 3)

    def test_analytics_growth_baseline_incomplete_tiers_and_market_data_sync(self):
        p = Portfolio.objects.create(user=self.customer, name='Growth Portfolio', base_currency='INR')
        inv_inr = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='Growth Stock', currency='INR',
            current_value=Decimal('500000.00'), is_active=True,
        )
        InvestmentValuation.objects.create(
            investment=inv_inr, valuation_date=date(2026, 1, 1), amount=Decimal('300000.00'),
            currency='INR', valuation_method='MARKET_PRICE', source='MANUAL', created_by=self.customer,
        )
        InvestmentValuation.objects.create(
            investment=inv_inr, valuation_date=date(2026, 2, 1), amount=Decimal('500000.00'),
            currency='INR', valuation_method='MARKET_PRICE', source='MANUAL', created_by=self.customer,
        )

        # User with missing-FX holding must classify into 'incomplete' tier rather than 'under_5L'
        p_jpy = Portfolio.objects.create(user=self.other, name='JPY Portfolio', base_currency='JPY')
        Investment.objects.create(
            user=self.other, portfolio=p_jpy, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='JPY Cash', currency='JPY',
            current_value=Decimal('10000000.00'), is_active=True,
        )

        growth = AdminAnalyticsService.get_historical_portfolio_growth(
            demo_mode='GENUINE_ONLY',
            reporting_currency='INR',
            start_date=date(2026, 1, 15),
            end_date=date(2026, 2, 10),
        )
        self.assertEqual(growth['baseline_snapshot_count'], 1)
        self.assertEqual(growth['missing_snapshot_holdings_count'], 1)
        self.assertFalse(growth['is_complete'])
        self.assertEqual(len(growth['series']), 2)
        self.assertEqual(growth['series'][0]['date'], '2026-01-15')
        self.assertEqual(growth['series'][0]['total_aum'], Decimal('300000.00'))
        self.assertEqual(growth['series'][1]['date'], '2026-02-01')
        self.assertEqual(growth['series'][1]['total_aum'], Decimal('500000.00'))

        dist = AdminAnalyticsService.get_user_portfolio_distribution(
            demo_mode='GENUINE_ONLY',
            reporting_currency='INR',
            include_user_rows=False,
        )
        self.assertNotIn('users', dist)
        self.assertEqual(dist['tier_distribution']['incomplete'], 1)

        Instrument.objects.create(
            symbol='INFY.NS', name='Infosys', asset_class=AssetClass.EQUITY,
            currency='INR', exchange='NSE', is_active=True,
        )
        Instrument.objects.create(
            symbol='TCS.NS', name='TCS', asset_class=AssetClass.EQUITY,
            currency='INR', exchange='NSE', is_active=True,
        )
        sync = AdminAnalyticsService.get_market_data_sync_status(include_instruments=False)
        self.assertEqual(sync['coverage_summary']['total_active_instruments'], 2)
        self.assertNotIn('instruments', sync)

    def test_cleanup_management_commands_dry_run_and_bounded_purge(self):
        now = timezone.now()
        AdminLoginRateLimit.objects.create(
            bucket_key='ip:198.51.100.77',
            bucket_type=AdminLoginRateLimit.BucketType.IP,
            attempt_count=1,
            window_started_at=now - timedelta(days=30),
        )
        Session.objects.create(
            session_key='expired-session-key-1234',
            session_data='dummy',
            expire_date=now - timedelta(days=2),
        )
        call_command('cleanup_admin_rate_limits', '--dry-run')
        call_command('cleanup_inactive_sessions', '--dry-run')
        self.assertEqual(AdminLoginRateLimit.objects.count(), 1)
        self.assertEqual(Session.objects.count(), 1)

        call_command('cleanup_admin_rate_limits')
        call_command('cleanup_inactive_sessions')
        self.assertEqual(AdminLoginRateLimit.objects.count(), 0)
        self.assertEqual(Session.objects.count(), 0)

    def test_unverified_and_stale_fx_completeness_across_user_portfolio_and_dashboard(self):
        today = timezone.now().astimezone(ZoneInfo('Asia/Kolkata')).date()
        # USD FX exactly 7 days old -> STALE within policy (included with STALE_DATA notice)
        FXRate.objects.create(
            base_currency='USD', quote_currency='INR',
            rate=Decimal('84.000000'), effective_date=today - timedelta(days=7),
        )
        # EUR FX 8 days old -> expired past 7-day policy (MISSING_FX / PARTIAL_FX)
        FXRate.objects.create(
            base_currency='EUR', quote_currency='INR',
            rate=Decimal('90.000000'), effective_date=today - timedelta(days=8),
        )

        p_unverified = Portfolio.objects.create(user=self.customer, name='Unverified Hold', base_currency='INR')
        Investment.objects.create(
            user=self.customer, portfolio=p_unverified, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='Unverified Cash', currency='INR',
            current_value=Decimal('50000.00'), is_active=True,
        )

        # Positive unverified holding NEVER returns COMPLETE across user, portfolio, overview, or tiers
        user_fin = AdminUserManagementService.aggregate_user_financials([self.customer.id])[self.customer.id]
        self.assertEqual(user_fin['unverified_valuation_count'], 1)
        self.assertEqual(user_fin['valuation_status'], 'PARTIAL_VALUATION')
        self.assertFalse(user_fin['is_complete'])

        port_detail = AdminPortfolioAssetService.get_portfolio_detail_payload(p_unverified)
        self.assertEqual(port_detail['financial_summary']['valuation_status'], 'PARTIAL_VALUATION')
        self.assertEqual(port_detail['financial_summary']['active_valuation_completeness']['unverified_valuation_count'], 1)

        tier_dist = AdminAnalyticsService.get_user_portfolio_distribution(demo_mode='GENUINE_ONLY', include_user_rows=False)
        self.assertEqual(tier_dist['tier_distribution']['incomplete'], 1)

        # Snapshot-backed USD (7d stale) -> STALE_DATA; expired EUR (8d) -> PARTIAL_FX
        p_stale = Portfolio.objects.create(user=self.other, name='Stale FX', base_currency='INR')
        inv_usd = Investment.objects.create(
            user=self.other, portfolio=p_stale, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='USD Stale', currency='USD',
            current_value=Decimal('100.00'), is_active=True,
        )
        InvestmentValuation.objects.create(
            investment=inv_usd, valuation_date=today, amount=Decimal('100.00'),
            currency='USD', valuation_method='BANK_BALANCE', source='MANUAL', created_by=self.other,
        )
        stale_fin = AdminUserManagementService.aggregate_user_financials([self.other.id])[self.other.id]
        self.assertEqual(stale_fin['valuation_status'], 'STALE_DATA')
        self.assertEqual(stale_fin['stale_fx_holdings_count'], 1)

        inv_eur = Investment.objects.create(
            user=self.other, portfolio=p_stale, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='EUR Expired', currency='EUR',
            current_value=Decimal('100.00'), is_active=True,
        )
        InvestmentValuation.objects.create(
            investment=inv_eur, valuation_date=today, amount=Decimal('100.00'),
            currency='EUR', valuation_method='BANK_BALANCE', source='MANUAL', created_by=self.other,
        )
        expired_fin = AdminUserManagementService.aggregate_user_financials([self.other.id])[self.other.id]
        self.assertEqual(expired_fin['valuation_status'], 'PARTIAL_FX')
        self.assertEqual(expired_fin['missing_fx_count'], 1)

    def test_cleanup_inactive_sessions_cursor_makes_forward_progress(self):
        from django.contrib.sessions.backends.db import SessionStore

        inactive_user = User.objects.create_user(
            email='inactive.cursor@example.com',
            password='StrongPass123!',
            full_name='Inactive Cursor User',
            is_active=False,
        )
        now = timezone.now()
        Session.objects.all().delete()
        cache.clear()

        for idx in range(3):
            store = SessionStore()
            store['_auth_user_id'] = str(self.customer.id)
            store.create()
            Session.objects.filter(session_key=store.session_key).update(
                expire_date=now + timedelta(hours=1, minutes=idx)
            )

        inactive_store = SessionStore()
        inactive_store['_auth_user_id'] = str(inactive_user.id)
        inactive_store.create()
        Session.objects.filter(session_key=inactive_store.session_key).update(
            expire_date=now + timedelta(hours=5)
        )

        call_command('cleanup_inactive_sessions', batch_size=2, max_batches=1)
        self.assertTrue(Session.objects.filter(session_key=inactive_store.session_key).exists())

        call_command('cleanup_inactive_sessions', batch_size=2, max_batches=1)
        self.assertFalse(Session.objects.filter(session_key=inactive_store.session_key).exists())

    def test_fx_lookup_parity_and_historical_growth_query_budget(self):
        """build_rate_lookup preserves get_rate parity while keeping historical growth O(1) SQL queries."""
        from django.db import connections
        from django.test.utils import CaptureQueriesContext

        from apps.analytics.services.fx_service import FXConversionService

        FXRate.objects.create(
            base_currency='USD', quote_currency='INR',
            rate=Decimal('85.000000'), effective_date=date(2026, 2, 1),
        )
        FXRate.objects.create(
            base_currency='USD', quote_currency='INR',
            rate=Decimal('86.000000'), effective_date=date(2026, 2, 5),
        )
        # Inverse INR -> GBP
        FXRate.objects.create(
            base_currency='INR', quote_currency='GBP',
            rate=Decimal('0.009200'), effective_date=date(2026, 2, 1),
        )
        # USD-triangulated EUR -> INR
        FXRate.objects.create(
            base_currency='EUR', quote_currency='USD',
            rate=Decimal('1.080000'), effective_date=date(2026, 2, 1),
        )
        # Expired JPY (> 7 days before 2026-02-15)
        FXRate.objects.create(
            base_currency='JPY', quote_currency='INR',
            rate=Decimal('0.560000'), effective_date=date(2026, 1, 20),
        )

        lookup = FXConversionService.build_rate_lookup(
            ['INR', 'USD', 'GBP', 'EUR', 'JPY'], 'INR',
            start_date=date(2026, 2, 1), end_date=date(2026, 2, 15),
        )
        for src in ('INR', 'USD', 'GBP', 'EUR', 'JPY'):
            for check_d in (date(2026, 2, 1), date(2026, 2, 3), date(2026, 2, 5), date(2026, 2, 15)):
                self.assertEqual(
                    lookup(src, check_d),
                    FXConversionService.get_rate(src, 'INR', check_d),
                    f"FX lookup parity mismatch for {src} on {check_d}",
                )

        p = Portfolio.objects.create(user=self.customer, name='FX Growth Port', base_currency='INR')
        inv_inr = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.EQUITY,
            asset_type='listed_stock', display_name='INR Stock', currency='INR',
            current_value=Decimal('1000.00'), is_active=True,
        )
        inv_usd = Investment.objects.create(
            user=self.customer, portfolio=p, category=AssetCategory.CASH,
            asset_type='savings_account', display_name='USD Cash', currency='USD',
            current_value=Decimal('100.00'), is_active=True,
        )
        for day_num in range(1, 11):
            d = date(2026, 2, day_num)
            InvestmentValuation.objects.create(
                investment=inv_inr, valuation_date=d, amount=Decimal('1000.00') + Decimal(day_num * 10),
                currency='INR', valuation_method='MARKET_PRICE', source='MANUAL', created_by=self.customer,
            )
            InvestmentValuation.objects.create(
                investment=inv_usd, valuation_date=d, amount=Decimal('100.00'),
                currency='USD', valuation_method='BANK_BALANCE', source='MANUAL', created_by=self.customer,
            )

        with CaptureQueriesContext(connections['default']) as ctx:
            growth = AdminAnalyticsService.get_historical_portfolio_growth(
                demo_mode='GENUINE_ONLY',
                reporting_currency='INR',
                start_date=date(2026, 2, 1),
                end_date=date(2026, 2, 10),
            )
        self.assertLessEqual(len(ctx), 6)
        self.assertTrue(growth['is_complete'])
        self.assertEqual(len(growth['series']), 10)
        self.assertEqual(growth['series'][0]['total_aum'], Decimal('9510.00'))
        self.assertEqual(growth['series'][-1]['total_aum'], Decimal('9700.00'))

    def test_market_data_sync_status_flags_future_dated_observations(self):
        """Future-dated observations are disclosed as FUTURE_DATED rather than FRESH."""
        from datetime import datetime
        from datetime import timezone as dt_timezone

        from apps.market_data.models import ObservationStatus, PriceObservation, PriceType
        from apps.market_data.models.observation import TrustClass
        from apps.market_data.services.system_publisher import SystemPublisher

        obs_time = timezone.now()
        inst = Instrument.objects.create(
            symbol='FUTSTK', name='Future Test Stock', asset_class=AssetClass.EQUITY,
            currency='INR', exchange='NSE', is_active=True,
        )
        PriceObservation.objects.using('market_data').create(
            instrument_id=inst.id,
            effective_at=obs_time,
            price_type=PriceType.LTP,
            value=Decimal('2500.0000'),
            currency='INR',
            unit='SHARES',
            status=ObservationStatus.PUBLISHED,
            trust_class=TrustClass.VERIFIED_OFFICIAL,
            is_synthetic=False,
            source='NSE_OFFICIAL',
            recorded_by_id=SystemPublisher.id,
            published_by_id=SystemPublisher.id,
            published_at=obs_time,
        )
        earlier_utc = (obs_time - timedelta(days=2)).astimezone(dt_timezone.utc)

        class _FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return earlier_utc.astimezone(tz) if tz else earlier_utc.replace(tzinfo=None)

        with patch('apps.analytics.services.admin_analytics_service.datetime', _FrozenDateTime):
            sync = AdminAnalyticsService.get_market_data_sync_status(include_instruments=True)
        self.assertEqual(sync['coverage_summary']['future_dated_count'], 1)
        matching = [item for item in sync['instruments'] if item['symbol'] == 'FUTSTK']
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]['status'], 'FUTURE_DATED')
