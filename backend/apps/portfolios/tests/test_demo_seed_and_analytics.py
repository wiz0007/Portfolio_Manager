"""
Comprehensive backend tests covering Section 13 of the Demo User Profiles,
Historical Investment Data, Market Data Synchronization, and Admin Analytics
Separation Engineering Requirement Document.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.analytics.services.admin_analytics_service import AdminAnalyticsService
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.market_data.adapters import EquityIndexAdapter, NormalizedObservation
from apps.market_data.models.coverage import PriceType, QuotationUnit
from apps.market_data.models.instrument import AssetClass, Instrument
from apps.market_data.models.observation import TrustClass
from apps.market_data.providers.coingecko.client import CoinGeckoClient
from apps.market_data.providers.mfapi.client import MFAPIClient
from apps.market_data.services.crypto_service import CryptoMarketDataService
from apps.market_data.services.equity_service import EquityMarketDataService
from apps.market_data.services.mutual_fund_service import MutualFundMarketDataService
from apps.market_data.services.scheduler_service import MarketDataSchedulerService
from apps.market_data.services.system_publisher import SystemPublisher
from apps.notifications.models import Notification
from apps.notifications.services import AlertEvaluationService
from apps.portfolios.models import Portfolio
from apps.portfolios.services.demo_seed import (
    DEMO_EMAIL_DOMAIN,
    DemoPortfolioSeedError,
    DemoPortfolioSeedService,
)
from apps.users.models import User
from apps.users.services.email_verification import EmailVerificationService
from apps.valuation.services.refresh_service import ValuationRefreshService
from apps.watchlists.models import WatchlistItem


class DemoUserAndSeedTests(TestCase):
    """Covers Section 13 tests 1 through 13: User model safety, guards, seeding, and data validity."""

    databases = {'default', 'market_data'}

    def setUp(self):
        self.genuine_user = User.objects.create_user(
            email='genuine.investor@example.com',
            password='StrongPassword123!',
            full_name='Genuine Investor',
        )

    def test_01_demo_user_creation_sets_is_demo_true(self):
        demo = User.objects.create_user(
            email=f'single.demo@{DEMO_EMAIL_DOMAIN}',
            password=None,
            full_name='Single Demo',
            is_demo=True,
        )
        self.assertTrue(demo.is_demo)
        self.assertFalse(demo.has_usable_password())

    def test_02_non_demo_user_defaults_to_is_demo_false(self):
        self.assertFalse(self.genuine_user.is_demo)
        self.assertTrue(self.genuine_user.has_usable_password())

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_03_migration_and_seeding_preserve_existing_genuine_users(self):
        DemoPortfolioSeedService.seed()
        self.genuine_user.refresh_from_db()
        self.assertFalse(self.genuine_user.is_demo)
        self.assertEqual(User.objects.filter(is_demo=False).count(), 1)
        self.assertEqual(User.objects.filter(is_demo=True).count(), 20)

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_04_seed_command_is_idempotent(self):
        call_command('seed_demo_portfolios')
        first_users = User.objects.filter(is_demo=True).count()
        first_portfolios = Portfolio.objects.filter(user__is_demo=True).count()
        first_investments = Investment.objects.filter(user__is_demo=True).count()
        first_txs = InvestmentTransaction.objects.filter(user__is_demo=True).count()
        first_vals = InvestmentValuation.objects.filter(investment__user__is_demo=True).count()

        res2 = DemoPortfolioSeedService.seed()
        self.assertEqual(res2['users_created'], 0)
        self.assertEqual(res2['portfolios_created'], 0)
        self.assertEqual(res2['investments_created'], 0)
        self.assertEqual(res2['transactions_created'], 0)
        self.assertEqual(res2['valuations_created'], 0)

        self.assertEqual(User.objects.filter(is_demo=True).count(), first_users)
        self.assertEqual(Portfolio.objects.filter(user__is_demo=True).count(), first_portfolios)
        self.assertEqual(Investment.objects.filter(user__is_demo=True).count(), first_investments)
        self.assertEqual(InvestmentTransaction.objects.filter(user__is_demo=True).count(), first_txs)
        self.assertEqual(InvestmentValuation.objects.filter(investment__user__is_demo=True).count(), first_vals)

    @override_settings(DEMO_SEED_ENABLED=False)
    def test_05_seed_guards_block_disabled_and_production_execution(self):
        with self.assertRaises(DemoPortfolioSeedError):
            DemoPortfolioSeedService.seed()

        with self.assertRaises(CommandError):
            call_command('seed_demo_portfolios')

        with patch.object(DemoPortfolioSeedService, 'is_production_like', return_value=True):
            with override_settings(DEMO_SEED_ENABLED=True):
                with self.assertRaises(DemoPortfolioSeedError):
                    DemoPortfolioSeedService.seed(allow_production=False)

        # Dry-run succeeds safely without mutating DB even when disabled
        call_command('seed_demo_portfolios', dry_run=True)
        self.assertEqual(User.objects.filter(is_demo=True).count(), 0)

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_06_all_20_demo_users_created_with_portfolios_holdings_and_histories(self):
        DemoPortfolioSeedService.seed()
        demo_users = list(User.objects.filter(is_demo=True).order_by('email'))
        self.assertEqual(len(demo_users), 20)

        emails = {u.email for u in demo_users}
        names = {u.full_name for u in demo_users}
        self.assertEqual(len(names), 20)
        for i in range(1, 21):
            self.assertIn(f'user{i}@{DEMO_EMAIL_DOMAIN}', emails)

        for u in demo_users:
            self.assertIsNotNone(u.email_verified_at)
            self.assertTrue(u.is_email_verified)
            self.assertTrue(Portfolio.objects.filter(user=u).exists(), f"{u.email} missing portfolio")
            self.assertTrue(Investment.objects.filter(user=u).exists(), f"{u.email} missing investment")
            self.assertTrue(InvestmentTransaction.objects.filter(user=u).exists(), f"{u.email} missing transactions")
            self.assertTrue(
                InvestmentValuation.objects.filter(investment__user=u).count() >= 2,
                f"{u.email} missing multi-point valuations",
            )

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_07_demo_accounts_credentials_verified_login_and_no_admin_privileges(self):
        # Also verify legacy demo.userXX@demo.portfoliomanager.local migrates in-place cleanly
        legacy = User.objects.create_user(
            email='demo.user01@demo.portfoliomanager.local',
            password=None,
            full_name='Aarav Sharma',
            is_demo=True,
        )
        DemoPortfolioSeedService.seed()
        self.assertEqual(User.objects.filter(is_demo=True).count(), 20)

        legacy.refresh_from_db()
        self.assertEqual(legacy.email, 'user1@gmail.com')
        self.assertIsNotNone(legacy.email_verified_at)
        self.assertTrue(legacy.check_password('@User001'))

        for i in range(1, 21):
            u = User.objects.get(email=f'user{i}@gmail.com')
            self.assertTrue(u.is_demo)
            self.assertFalse(u.is_staff)
            self.assertFalse(u.is_superuser)
            self.assertIsNotNone(u.email_verified_at)
            self.assertTrue(u.check_password(f'@User{i:03d}'))

        # Cannot grant privileges to a demo account
        legacy.is_staff = True
        with self.assertRaises(ValidationError):
            legacy.save()

        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email=f'admin.demo@{DEMO_EMAIL_DOMAIN}',
                password='StrongPassword123!',
                full_name='Bad Admin Demo',
                is_demo=True,
            )

        # Demo users can log in through the real login API with @User001..@User020
        client = APIClient()
        bad_resp = client.post(
            '/api/v1/auth/login/',
            {'email': 'user1@gmail.com', 'password': 'WrongPassword123!'},
            format='json',
        )
        self.assertEqual(bad_resp.status_code, 400)

        ok_resp = client.post(
            '/api/v1/auth/login/',
            {'email': 'user1@gmail.com', 'password': '@User001'},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 200)

        client20 = APIClient()
        ok_resp20 = client20.post(
            '/api/v1/auth/login/',
            {'email': 'user20@gmail.com', 'password': '@User020'},
            format='json',
        )
        self.assertEqual(ok_resp20.status_code, 200)

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_08_email_verification_and_notifications_suppressed_for_demo_users(self):
        DemoPortfolioSeedService.seed()
        demo_user = User.objects.filter(is_demo=True).first()
        mail.outbox.clear()

        sent = EmailVerificationService.send_verification_email(demo_user)
        self.assertFalse(sent)
        self.assertEqual(len(mail.outbox), 0)

        ok, code = EmailVerificationService.resend_verification_email(demo_user.email)
        self.assertTrue(ok)
        self.assertEqual(code, 'sent')
        self.assertEqual(len(mail.outbox), 0)

        # Watchlist alert notifications must skip demo users even when target is hit
        inst = Instrument.objects.filter(asset_class=AssetClass.EQUITY).first()
        WatchlistItem.objects.create(
            user=demo_user,
            instrument_id=inst.id,
            target_price=Decimal('100.0000'),
        )
        WatchlistItem.objects.create(
            user=self.genuine_user,
            instrument_id=inst.id,
            target_price=Decimal('100.0000'),
        )
        AlertEvaluationService.evaluate_watchlist_price_alerts(inst, Decimal('1500.00'))
        self.assertEqual(Notification.objects.filter(user=demo_user).count(), 0)
        self.assertEqual(Notification.objects.filter(user=self.genuine_user).count(), 1)

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_09_all_seven_asset_categories_represented(self):
        DemoPortfolioSeedService.seed()
        seeded_categories = set(
            Investment.objects.filter(user__is_demo=True).values_list('category', flat=True)
        )
        expected = {c.value for c in AssetCategory}
        self.assertEqual(seeded_categories, expected)

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_10_market_linked_holdings_link_to_canonical_instruments(self):
        DemoPortfolioSeedService.seed()
        market_linked = Investment.objects.filter(
            user__is_demo=True,
            category__in=[AssetCategory.EQUITY, AssetCategory.MUTUAL_FUNDS, AssetCategory.CRYPTO],
        )
        self.assertGreater(market_linked.count(), 0)
        for inv in market_linked:
            self.assertIsNotNone(inv.instrument_id, f"Missing Instrument link on {inv.display_name}")

    @override_settings(DEMO_SEED_ENABLED=True)
    def test_11_12_13_transactions_and_valuations_valid_no_future_dates(self):
        target_date = date(2026, 12, 5)
        DemoPortfolioSeedService.seed(target_date=target_date)
        eff_limit = DemoPortfolioSeedService.resolve_effective_target_date(target_date)

        # 11. Transactions chronological & valid units / net quantities
        for inv in Investment.objects.filter(user__is_demo=True).select_related('instrument'):
            txs = list(
                InvestmentTransaction.objects.filter(investment=inv).order_by('transaction_date', 'created_at')
            )
            self.assertGreaterEqual(len(txs), 1)
            running_units = Decimal('0')
            for tx in txs:
                self.assertLessEqual(tx.transaction_date, eff_limit)
                self.assertGreaterEqual(tx.amount, Decimal('0'))
                t = tx.transaction_type.upper()
                if t in ('INITIAL_PURCHASE', 'BUY'):
                    running_units += tx.units
                elif t == 'SELL':
                    self.assertLessEqual(tx.units, running_units)
                    running_units -= tx.units

            if inv.category in (AssetCategory.EQUITY, AssetCategory.MUTUAL_FUNDS, AssetCategory.CRYPTO):
                self.assertEqual(inv.quantity, running_units)

            # 12 & 13. Valuations positive, finite, bounded by eff_limit, provenance labeled
            vals = list(InvestmentValuation.objects.filter(investment=inv).order_by('valuation_date'))
            self.assertGreaterEqual(len(vals), 1)
            for v in vals:
                self.assertLessEqual(v.valuation_date, eff_limit)
                self.assertGreater(v.amount, Decimal('0'))
                self.assertIn(v.source, ('DEMO_MARKET_HISTORY', 'DEMO_MANUAL_HISTORY', 'DEMO_CONTRACTUAL_HISTORY'))
                self.assertTrue(v.metadata.get('is_demo'))


class MarketSyncAndAdminAnalyticsTests(TestCase):
    """Covers Section 13 tests 14 through 20: live sync refresh, error isolation, FX & admin analytics, API isolation."""

    databases = {'default', 'market_data'}

    @override_settings(DEMO_SEED_ENABLED=True)
    def setUp(self):
        self.genuine_user = User.objects.create_user(
            email='real.owner@example.com',
            password='StrongPassword123!',
            full_name='Real Owner',
        )
        self.genuine_portfolio = Portfolio.objects.create(
            user=self.genuine_user,
            name='Real Core Portfolio',
            base_currency='INR',
        )
        DemoPortfolioSeedService.seed()

    def test_14_equity_sync_updates_both_demo_and_genuine_holdings(self):
        rel_inst = Instrument.objects.get(symbol='RELIANCE', asset_class=AssetClass.EQUITY)
        genuine_rel = Investment.objects.create(
            user=self.genuine_user,
            portfolio=self.genuine_portfolio,
            instrument=rel_inst,
            category=AssetCategory.EQUITY,
            asset_type='listed_stock',
            display_name='RELIANCE Real Holding',
            currency='INR',
            valuation_method='MARKET_PRICE',
            initial_value=Decimal('120000.0000'),
            current_value=Decimal('120000.0000'),
        )
        genuine_rel._custom_details = {'symbol': 'RELIANCE', 'quantity': Decimal('100')}
        from apps.assets.models.details import EquityDetail
        EquityDetail.objects.create(
            investment=genuine_rel,
            company_name='Reliance Industries Ltd',
            symbol='RELIANCE',
            exchange='NSE',
            quantity=Decimal('100'),
            average_buy_price=Decimal('1200.0000'),
            purchase_date=date(2025, 1, 10),
        )

        demo_rel = Investment.objects.filter(
            user__is_demo=True,
            instrument=rel_inst,
            category=AssetCategory.EQUITY,
        ).first()
        self.assertIsNotNone(demo_rel)
        new_price = Decimal('1500.0000')
        obs_dt = datetime.now(timezone.utc)

        mock_obs = NormalizedObservation(
            instrument_id=str(rel_inst.id),
            effective_at=obs_dt,
            price_type=PriceType.LTP,
            value=new_price,
            open_price=Decimal('1490.0000'),
            high_price=Decimal('1510.0000'),
            low_price=Decimal('1485.0000'),
            volume=100000,
            currency='INR',
            unit=QuotationUnit.SHARES,
            source='YAHOO_FINANCE_FEED',
            trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
        )

        with patch.object(EquityIndexAdapter, 'fetch_history', return_value=[mock_obs]):
            sync_res = EquityMarketDataService.sync_prices(symbols=['RELIANCE'], publisher=SystemPublisher())

        self.assertEqual(sync_res['synced'], 1)
        self.assertEqual(sync_res['errors'], [])

        refresh_res = ValuationRefreshService.process_pending_publication_events(limit=50)
        self.assertGreaterEqual(refresh_res['processed'], 1)

        genuine_rel.refresh_from_db()
        demo_rel.refresh_from_db()
        self.assertEqual(genuine_rel.current_value, Decimal('150000.0000'))
        self.assertEqual(demo_rel.current_value, (demo_rel.quantity * new_price).quantize(Decimal('0.01')))

    def test_15_mutual_fund_sync_updates_both_demo_and_genuine_holdings(self):
        ppfas_inst = Instrument.objects.get(scheme_code='122639', asset_class=AssetClass.MUTUAL_FUND)
        genuine_mf = Investment.objects.create(
            user=self.genuine_user,
            portfolio=self.genuine_portfolio,
            instrument=ppfas_inst,
            category=AssetCategory.MUTUAL_FUNDS,
            asset_type='mutual_fund',
            display_name='Parag Parikh Real MF',
            currency='INR',
            valuation_method='NAV',
            initial_value=Decimal('90000.0000'),
            current_value=Decimal('90000.0000'),
        )
        from apps.assets.models.details import MutualFundDetail
        MutualFundDetail.objects.create(
            investment=genuine_mf,
            amc_name='PPFAS Mutual Fund',
            scheme_name=ppfas_inst.name,
            units=Decimal('1000.0000'),
            average_purchase_nav=Decimal('90.0000'),
            purchase_date=date(2025, 2, 1),
        )

        demo_mf = Investment.objects.filter(user__is_demo=True, instrument=ppfas_inst).first()
        self.assertIsNotNone(demo_mf)
        today_str = datetime.now(timezone.utc).strftime('%d-%m-%Y')
        mock_payload = {
            'meta': {'fund_house': 'PPFAS', 'scheme_name': ppfas_inst.name},
            'data': [{'date': today_str, 'nav': '105.0000'}],
        }

        with patch.object(MFAPIClient, 'get_scheme', return_value=mock_payload):
            res = MutualFundMarketDataService.sync_nav(scheme_codes=['122639'], publisher=SystemPublisher())

        self.assertEqual(res['synced'], 1)
        ValuationRefreshService.process_pending_publication_events(limit=50)

        genuine_mf.refresh_from_db()
        demo_mf.refresh_from_db()
        self.assertEqual(genuine_mf.current_value, Decimal('105000.0000'))
        self.assertEqual(demo_mf.current_value, (demo_mf.quantity * Decimal('105.0000')).quantize(Decimal('0.01')))

    def test_16_crypto_sync_updates_both_demo_and_genuine_holdings(self):
        btc_inst = Instrument.objects.get(symbol='BTC', asset_class=AssetClass.CRYPTO)
        genuine_btc = Investment.objects.create(
            user=self.genuine_user,
            portfolio=self.genuine_portfolio,
            instrument=btc_inst,
            category=AssetCategory.CRYPTO,
            asset_type='cryptocurrency',
            display_name='Real BTC Holding',
            currency='INR',
            valuation_method='MARKET_PRICE',
            initial_value=Decimal('600000.0000'),
            current_value=Decimal('600000.0000'),
        )
        from apps.assets.models.details import CryptoDetail
        CryptoDetail.objects.create(
            investment=genuine_btc,
            token_name='Bitcoin',
            symbol='BTC',
            network='Bitcoin',
            quantity=Decimal('0.10000000'),
            purchase_price_per_token=Decimal('6000000.0000'),
            purchase_date=date(2025, 3, 1),
        )

        demo_btc = Investment.objects.filter(user__is_demo=True, instrument=btc_inst).first()
        self.assertIsNotNone(demo_btc)
        now_iso = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        mock_markets = [{
            'id': 'bitcoin',
            'symbol': 'btc',
            'name': 'Bitcoin',
            'current_price': 8500000.0,
            'high_24h': 8600000.0,
            'low_24h': 8400000.0,
            'total_volume': 5000000000,
            'market_cap': 1500000000000,
            'price_change_24h': 100000.0,
            'price_change_percentage_24h': 1.19,
            'last_updated': now_iso,
        }]

        with patch.object(CoinGeckoClient, 'get_markets', return_value=mock_markets):
            res = CryptoMarketDataService.sync_prices(coin_ids=['bitcoin'], publisher=SystemPublisher())

        self.assertEqual(res['synced'], 1)
        ValuationRefreshService.process_pending_publication_events(limit=50)

        genuine_btc.refresh_from_db()
        demo_btc.refresh_from_db()
        self.assertEqual(genuine_btc.current_value, Decimal('850000.0000'))
        self.assertEqual(demo_btc.current_value, (demo_btc.quantity * Decimal('8500000.0000')).quantize(Decimal('0.01')))

    def test_17_provider_failure_isolated_and_preserves_last_valid_valuation(self):
        demo_btc = Investment.objects.filter(user__is_demo=True, instrument__symbol='BTC').first()
        prior_value = demo_btc.current_value

        with patch.object(MarketDataSchedulerService, 'is_job_due', return_value=True):
            with patch.object(CryptoMarketDataService, 'sync_prices', side_effect=ConnectionError('CoinGecko timeout')):
                with patch.object(
                    MutualFundMarketDataService,
                    'sync_nav',
                    return_value={'synced': 1, 'corrected': 0, 'errors': []},
                ):
                    with patch.object(
                        EquityMarketDataService,
                        'sync_prices',
                        return_value={'synced': 1, 'skipped': 0, 'processed': 1, 'errors': []},
                    ):
                        with patch.object(CoinGeckoClient, 'ping', return_value=False):
                            with patch.object(MFAPIClient, 'ping', return_value=True):
                                results = MarketDataSchedulerService.run_all_due_jobs()

        self.assertEqual(results['crypto_prices']['status'], 'FAILED')
        self.assertEqual(results['crypto_prices']['failure_category'], 'NETWORK_ERROR')
        self.assertEqual(results['mf_nav']['status'], 'SUCCESS')
        self.assertEqual(results['equity_prices']['status'], 'SUCCESS')

        demo_btc.refresh_from_db()
        self.assertEqual(demo_btc.current_value, prior_value)

    def test_18_admin_analytics_cleanly_separates_genuine_demo_and_combined(self):
        # Give genuine user one known ₹100,000 holding
        Investment.objects.create(
            user=self.genuine_user,
            portfolio=self.genuine_portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Genuine Cash',
            currency='INR',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('100000.0000'),
            current_value=Decimal('100000.0000'),
        )

        genuine_only = AdminAnalyticsService.get_platform_overview(demo_mode='GENUINE_ONLY')
        demo_only = AdminAnalyticsService.get_platform_overview(demo_mode='DEMO_ONLY')
        combined = AdminAnalyticsService.get_platform_overview(demo_mode='COMBINED')

        self.assertFalse(genuine_only['includes_demo_data'])
        self.assertEqual(genuine_only['total_users'], 1)
        self.assertEqual(genuine_only['total_aum'], Decimal('100000.00'))

        self.assertTrue(demo_only['includes_demo_data'])
        self.assertEqual(demo_only['total_users'], 20)
        self.assertGreater(demo_only['total_aum'], Decimal('0.00'))

        self.assertTrue(combined['includes_demo_data'])
        self.assertEqual(combined['total_users'], 21)
        self.assertEqual(combined['total_aum'], genuine_only['total_aum'] + demo_only['total_aum'])

        cat_dist = AdminAnalyticsService.get_asset_category_distribution(demo_mode='DEMO_ONLY')
        self.assertEqual(len(cat_dist['categories']), 7)

        growth = AdminAnalyticsService.get_historical_portfolio_growth(demo_mode='DEMO_ONLY')
        self.assertGreater(len(growth['series']), 1)

        user_dist = AdminAnalyticsService.get_user_portfolio_distribution(demo_mode='DEMO_ONLY')
        self.assertEqual(user_dist['user_count'], 20)
        self.assertGreater(user_dist['users'][0]['total_value'], Decimal('5000000.00'))

        sync_status = AdminAnalyticsService.get_market_data_sync_status()
        self.assertIn('equity_prices', sync_status['scheduler_jobs'])
        self.assertGreater(sync_status['coverage_summary']['total_active_instruments'], 0)

    def test_19_mixed_currency_aggregation_uses_fx_normalization_not_blind_sum(self):
        # User 13 holds a USD savings balance converted via seeded USD->INR FXRate.
        demo_13 = User.objects.get(email=f'user13@{DEMO_EMAIL_DOMAIN}')
        usd_inv = Investment.objects.get(user=demo_13, currency='USD')
        usd_only = usd_inv.current_value

        summary = AdminAnalyticsService.get_user_portfolio_distribution(
            demo_mode='DEMO_ONLY',
            reporting_currency='INR',
        )
        row_13 = next(u for u in summary['users'] if u['email'] == demo_13.email)
        # Must be far greater than raw INR + raw USD sum (since 1 USD = 84.5 INR)
        inr_only_inv = Investment.objects.filter(user=demo_13, currency='INR')
        raw_inr = sum(i.current_value for i in inr_only_inv)
        self.assertGreater(row_13['total_value'], raw_inr + usd_only + Decimal('100000.00'))

        # If an unmapped currency is encountered, report unconverted explicitly rather than mixing blindly
        Investment.objects.create(
            user=self.genuine_user,
            portfolio=self.genuine_portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Unmapped CHF Holding',
            currency='CHF',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('5000.0000'),
            current_value=Decimal('5000.0000'),
        )
        g_summary = AdminAnalyticsService.get_platform_overview(demo_mode='GENUINE_ONLY', reporting_currency='INR')
        self.assertEqual(g_summary['unconverted_holdings_count'], 1)
        self.assertEqual(g_summary['missing_fx_currencies'], ['CHF'])
        self.assertEqual(g_summary['total_aum'], Decimal('0.00'))

    def test_20_user_facing_apis_remain_strictly_isolated_from_demo_data(self):
        client = APIClient()
        client.force_authenticate(user=self.genuine_user)

        p_resp = client.get('/api/v1/portfolios/')
        self.assertEqual(p_resp.status_code, 200)
        p_data = p_resp.data if isinstance(p_resp.data, list) else p_resp.data.get('results', [])
        self.assertEqual(len(p_data), 1)
        self.assertEqual(p_data[0]['name'], 'Real Core Portfolio')

        i_resp = client.get('/api/v1/investments/')
        self.assertEqual(i_resp.status_code, 200)
        i_data = i_resp.data if isinstance(i_resp.data, list) else i_resp.data.get('results', [])
        self.assertEqual(len(i_data), 0)
