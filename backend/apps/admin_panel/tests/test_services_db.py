"""Layer B: Database-backed service tests for Sprint 1-3 ORM sorting, FX, activity, and rollbacks."""
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.admin_panel.models import AdminAuditLog, AdminEmailAllowlist, AdminLoginRateLimit
from apps.admin_panel.services.asset_detail_mapper import resolve_acquisition_date
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService
from apps.admin_panel.services.portfolio_asset_service import AdminPortfolioAssetService
from apps.admin_panel.services.user_management_service import AdminUserManagementService
from apps.analytics.models.fx import FXRate
from apps.assets.api.v1.serializers.investment import InvestmentUpdateSerializer
from apps.assets.models.details import CashAccountDetail, EquityDetail
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import User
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
        AdminEmailAllowlist.objects.create(email=self.staff.email, is_enabled=True)
        AdminEmailAllowlist.objects.create(email=self.superuser.email, is_enabled=True)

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
        today = timezone.now().date()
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
        self.assertEqual(AdminAuditLog.objects.count(), 0)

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
