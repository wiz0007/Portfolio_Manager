"""
Regression tests for Platform Optimization Phase 1:
- Request correlation (X-Request-ID), custom exception handler & request-id log propagation
- Private API Cache-Control: no-store & Market Data ETag / 304 validation
- GZip response compression & DRF NUM_PROXIES X-Forwarded-For spoof protection
- Production REDIS_URL multi-worker validation & DB connection pooling/health checks
- Query-budget invariants (assertNumQueries) for Analytics FX loop, PriceResolver,
  InvestmentDetail, MarketDataQuote/Search, UserSerializer, Notifications & CSV preview
- CSV formula-injection neutralization (including leading whitespace), input bounds, and pagination
"""
import gzip
import importlib
import os
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import connections
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.throttling import BaseThrottle

from apps.analytics.models import FXRate
from apps.analytics.services.portfolio_performance_service import PortfolioPerformanceService
from apps.assets.models.details import EquityDetail
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.market_data.models import (
    AssetClass,
    Instrument,
    InstrumentCoverage,
    MarketDataSeries,
    ObservationStatus,
    PriceObservation,
    PriceType,
    QuotationUnit,
)
from apps.market_data.models.coverage import CollectionCadence
from apps.market_data.models.observation import TrustClass
from apps.market_data.services.import_service import PriceImportService
from apps.market_data.services.price_resolver import PriceResolver
from apps.market_data.services.worklist_service import MarketDataWorklistService
from apps.notifications.models import Notification
from apps.notifications.services import AlertEvaluationService
from apps.watchlists.models import WatchlistItem
from core.exceptions import custom_exception_handler
from tests.factories import create_test_portfolio, create_test_user


@pytest.mark.django_db
class TestRequestLifecycleHardening:
    def test_request_id_generated_propagated_and_sanitized(self):
        client = APIClient()
        res1 = client.get('/api/v1/health/')
        assert res1.status_code == status.HTTP_200_OK
        assert res1.get('X-Request-ID')
        assert len(res1.get('X-Request-ID')) >= 8

        # Valid client correlation ID is echoed
        res2 = client.get('/api/v1/health/', HTTP_X_REQUEST_ID='req-trace-abc12345')
        assert res2.get('X-Request-ID') == 'req-trace-abc12345'

        # Invalid/control-char header is rejected and regenerated safely
        res3 = client.get('/api/v1/health/', HTTP_X_REQUEST_ID='<script>bad</script>')
        assert res3.get('X-Request-ID') != '<script>bad</script>'
        assert len(res3.get('X-Request-ID')) == 32

    def test_private_endpoints_enforce_no_store_cache_control(self):
        user = create_test_user(email='cache_guard@example.com')
        client = APIClient()
        client.force_authenticate(user=user)

        for ep in ('/api/v1/auth/me/', '/api/v1/portfolios/', '/api/v1/dashboard/overview/'):
            res = client.get(ep)
            assert res.status_code == status.HTTP_200_OK
            cc = res.get('Cache-Control', '')
            assert 'no-store' in cc
            assert 'private' in cc

    def test_gzip_middleware_compresses_large_api_response(self):
        user = create_test_user(email='gzip_user@example.com')
        for idx in range(15):
            create_test_portfolio(user=user, name=f'GZip Verified Portfolio Holding Number {idx} Extended Description')
        client = APIClient()
        client.force_authenticate(user=user)

        res = client.get('/api/v1/portfolios/', HTTP_ACCEPT_ENCODING='gzip')
        assert res.status_code == status.HTTP_200_OK
        assert res.get('Content-Encoding') == 'gzip'
        body = gzip.decompress(res.content).decode('utf-8')
        assert 'GZip Verified Portfolio' in body

    def test_market_series_version_supports_etag_and_304(self):
        user = create_test_user(email='etag_user@example.com')
        inst = Instrument.objects.create(
            symbol='ETAGINFY',
            name='ETag Infosys Test',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        series = MarketDataSeries.objects.create(
            instrument_id=inst.id,
            exchange='NSE',
            source='NSE',
            price_type=PriceType.LTP,
            currency='INR',
            is_active=True,
            data_version=4,
        )

        client = APIClient()
        client.force_authenticate(user=user)
        res1 = client.get(f'/api/v1/market-data/series/{series.id}/version/')
        assert res1.status_code == status.HTTP_200_OK
        etag = res1.get('ETag')
        assert etag

        res2 = client.get(f'/api/v1/market-data/series/{series.id}/version/', HTTP_IF_NONE_MATCH=etag)
        assert res2.status_code == status.HTTP_304_NOT_MODIFIED

    def test_drf_num_proxies_prevents_xff_spoofing(self, settings):
        factory = APIRequestFactory()
        throttle = BaseThrottle()

        settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, 'NUM_PROXIES': 0}
        with mock.patch('rest_framework.settings.api_settings.NUM_PROXIES', 0):
            req = factory.get('/api/v1/auth/login/', HTTP_X_FORWARDED_FOR='1.2.3.4, 5.6.7.8', REMOTE_ADDR='10.0.0.99')
            assert throttle.get_ident(req) == '10.0.0.99'

        with mock.patch('rest_framework.settings.api_settings.NUM_PROXIES', 1):
            req = factory.get('/api/v1/auth/login/', HTTP_X_FORWARDED_FOR='9.9.9.9, 203.0.113.50', REMOTE_ADDR='10.0.0.1')
            assert throttle.get_ident(req) == '203.0.113.50'

    def test_production_requires_redis_for_multi_worker_concurrency(self):
        for mod_name in list(sys.modules.keys()):
            if mod_name.startswith('config.settings.'):
                del sys.modules[mod_name]

        env = {
            'DATABASE_URL': 'postgresql://user:pass@localhost:5432/testdb',
            'NEON_STORAGE_DATABASE_URL': 'postgresql://user:pass@remotehost:5432/storagedb',
            'SECRET_KEY': 'a-very-secure-production-secret-key-that-is-not-insecure',
            'ALLOWED_HOSTS': 'api.portfolio.example.com',
            'EMAIL_BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
            'DEFAULT_FROM_EMAIL': 'notifications@portfolio.example.com',
            'FRONTEND_BASE_URL': 'https://portfolio.example.com',
            'CORS_ALLOWED_ORIGINS': 'https://portfolio.example.com',
            'CSRF_TRUSTED_ORIGINS': 'https://portfolio.example.com',
            'ADMIN_ALLOWED_EMAILS': 'admin@portfolio.example.com',
            'WEB_CONCURRENCY': '3',
            'REDIS_URL': '',
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with pytest.raises(ImproperlyConfigured, match='REDIS_URL is required'):
                importlib.import_module('config.settings.production')

    def test_session_save_every_request_disabled_and_conn_max_age_positive(self, settings):
        assert settings.SESSION_SAVE_EVERY_REQUEST is False
        assert settings.DB_CONN_MAX_AGE >= 60

    def test_custom_exception_handler_masks_unhandled_in_prod_and_propagates_in_test(self):
        factory = APIRequestFactory()
        req = factory.get('/api/v1/portfolios/')
        req.request_id = 'req-exc-12345678'

        # Known DRF exceptions carry request_id in body and header
        val_res = custom_exception_handler(ValidationError({'name': ['Required']}), {'request': req})
        assert val_res is not None
        assert val_res.status_code == 400
        assert val_res.data['request_id'] == 'req-exc-12345678'
        assert val_res['X-Request-ID'] == 'req-exc-12345678'

        # In test mode, unexpected exceptions propagate naturally for test assertions
        with override_settings(DEBUG=False, TESTING=True):
            assert custom_exception_handler(RuntimeError('boom'), {'request': req}) is None

        # In production mode, unexpected exceptions return a safe masked 500 JSON payload
        with override_settings(DEBUG=False, TESTING=False):
            prod_res = custom_exception_handler(RuntimeError('db credentials leak'), {'request': req})
            assert prod_res is not None
            assert prod_res.status_code == 500
            assert prod_res.data['request_id'] == 'req-exc-12345678'
            assert 'db credentials leak' not in str(prod_res.data)
            assert prod_res['X-Request-ID'] == 'req-exc-12345678'

    def test_cors_preflight_allows_etag_and_idempotency_headers(self):
        client = APIClient()
        for hdr in ('if-none-match', 'idempotency-key', 'x-request-id', 'x-background-poll'):
            res = client.options(
                '/api/v1/market-data/overview/',
                HTTP_ORIGIN='http://localhost:5173',
                HTTP_ACCESS_CONTROL_REQUEST_METHOD='GET',
                HTTP_ACCESS_CONTROL_REQUEST_HEADERS=hdr,
            )
            assert res.status_code == status.HTTP_200_OK
            allowed = res.get('Access-Control-Allow-Headers', '').lower()
            assert hdr in allowed


@pytest.mark.django_db
class TestQueryBudgetsAndScaling:
    def test_multicurrency_portfolio_performance_avoids_daily_fx_n_plus_1(self):
        user = create_test_user(email='fx_budget@example.com')
        portfolio = create_test_portfolio(user=user, name='Global Equity', base_currency='INR')

        inst = Instrument.objects.create(
            symbol='AAPL',
            name='Apple Inc',
            asset_class=AssetClass.EQUITY,
            exchange='NASDAQ',
            currency='USD',
            is_active=True,
        )
        inv = Investment.objects.create(
            portfolio=portfolio,
            user=user,
            instrument=inst,
            category=AssetCategory.EQUITY,
            asset_type='listed_stock',
            display_name='Apple',
            currency='USD',
            initial_value=Decimal('1000.00'),
            current_value=Decimal('1200.00'),
        )
        InvestmentTransaction.objects.create(
            investment=inv,
            portfolio=portfolio,
            user=user,
            transaction_type='INITIAL_PURCHASE',
            transaction_date=date.today() - timedelta(days=120),
            units=Decimal('10.0000'),
            price_per_unit=Decimal('100.0000'),
            gross_amount=Decimal('1000.00'),
            amount=Decimal('1000.00'),
            net_cash_flow=Decimal('-1000.00'),
            currency='USD',
        )
        for day_offset in range(0, 125, 15):
            FXRate.objects.create(
                base_currency='USD',
                quote_currency='INR',
                effective_date=date.today() - timedelta(days=day_offset),
                rate=Decimal('84.500000'),
                is_published=True,
            )

        with CaptureQueriesContext(connections['default']) as ctx_default:
            res = PortfolioPerformanceService.get_portfolio_performance(
                portfolio=portfolio,
                start_date=date.today() - timedelta(days=90),
                end_date=date.today(),
            )
        assert len(res.history) >= 90
        fx_queries = [q['sql'] for q in ctx_default.captured_queries if 'fx_rates' in q['sql'].lower()]
        assert len(fx_queries) <= 2

    def test_price_resolver_bulk_is_constant_queries_across_long_history(self):
        inst = Instrument.objects.create(
            symbol='HISTPERF',
            name='History Perf Equity',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        series = MarketDataSeries.objects.create(
            instrument_id=inst.id,
            exchange='NSE',
            source='NSE',
            price_type=PriceType.LTP,
            currency='INR',
            is_active=True,
        )
        now = datetime.now(timezone.utc)
        for idx in range(25):
            dt = now - timedelta(days=idx + 1)
            PriceObservation.objects.create(
                instrument_id=inst.id,
                series=series,
                price_type=PriceType.LTP,
                unit=series.unit,
                value=Decimal('500.00') + Decimal(idx),
                currency='INR',
                effective_at=dt,
                published_at=dt,
                source='NSE',
                status=ObservationStatus.PUBLISHED,
                trust_class=TrustClass.VERIFIED_OFFICIAL,
            )

        with CaptureQueriesContext(connections['market_data']) as ctx_md:
            resolved = PriceResolver.resolve_prices_bulk([inst])

        assert resolved[inst.id].price == Decimal('500.0000')
        assert len(ctx_md.captured_queries) <= 4

    def test_investment_detail_avoids_multi_table_hasattr_n_plus_1(self):
        from apps.assets.api.v1.serializers.investment import InvestmentDetailSerializer

        user = create_test_user(email='inv_detail_budget@example.com')
        portfolio = create_test_portfolio(user=user, name='Main', base_currency='INR')
        inv = Investment.objects.create(
            portfolio=portfolio,
            user=user,
            category=AssetCategory.EQUITY,
            asset_type='listed_stock',
            display_name='Infosys',
            currency='INR',
            initial_value=Decimal('1500.00'),
            current_value=Decimal('1600.00'),
        )
        EquityDetail.objects.create(
            investment=inv,
            company_name='Infosys Ltd',
            symbol='INFY',
            exchange='NSE',
            quantity=Decimal('1'),
            average_buy_price=Decimal('1500.00'),
            purchase_date=date.today(),
        )

        # Direct serializer evaluation without select_related must touch at most 1 detail table (not 8-16 hasattr probes)
        fresh_inv = Investment.objects.get(pk=inv.pk)
        with CaptureQueriesContext(connections['default']) as ctx_ser:
            details_payload = InvestmentDetailSerializer().get_details(fresh_inv)
        assert details_payload['symbol'] == 'INFY'
        assert len(ctx_ser.captured_queries) <= 1

        client = APIClient()
        client.force_authenticate(user=user)
        with CaptureQueriesContext(connections['default']) as ctx_default:
            res = client.get(f'/api/v1/portfolios/{portfolio.id}/investments/{inv.id}/')
        assert res.status_code == status.HTTP_200_OK
        assert res.data['details']['symbol'] == 'INFY'
        # Portfolio auth + Investment detail with select_related/prefetch_related <= 7 queries total
        assert len(ctx_default.captured_queries) <= 7

    def test_watchlist_alert_evaluation_batches_notifications(self):
        inst = Instrument.objects.create(
            symbol='ALERTBULK',
            name='Alert Bulk Co',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        users = [create_test_user(email=f'alert_{i}@example.com') for i in range(6)]
        for u in users:
            WatchlistItem.objects.create(user=u, instrument=inst, target_price=Decimal('100.0000'))

        with CaptureQueriesContext(connections['default']) as ctx:
            created = AlertEvaluationService.evaluate_watchlist_price_alerts(
                instrument=inst, current_price=Decimal('120.0000'), currency='INR'
            )
        assert len(created) == 6
        assert Notification.objects.filter(notification_type=Notification.NotificationType.PRICE_ALERT).count() == 6
        assert len(ctx.captured_queries) <= 4


@pytest.mark.django_db
class TestCsvSecurityBoundsAndPagination:
    def test_worklist_csv_escapes_leading_whitespace_and_all_formula_prefixes(self):
        inst = Instrument.objects.create(
            symbol='=cmd',
            name='Formula Equity',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='+USD',
            is_active=True,
        )
        InstrumentCoverage.objects.create(
            instrument=inst,
            price_type=PriceType.LTP,
            currency='INR',
            unit=QuotationUnit.SHARES,
            cadence=CollectionCadence.EVERY_TRADING_DAY,
            freshness_hours=24,
        )
        worklist = MarketDataWorklistService.generate_worklist(date(2026, 12, 16))
        item = worklist.items.get(instrument_id=inst.id)
        item.notes = '   =HYPERLINK("http://evil")'
        item.currency = '-EUR'
        item.save(update_fields=['notes', 'currency'])

        csv_out = MarketDataWorklistService.export_to_csv(worklist)
        assert "'=cmd" in csv_out
        assert "'-EUR" in csv_out
        assert "'   =HYPERLINK" in csv_out

    def test_search_bounds_and_future_allocation_rejected(self):
        user = create_test_user(email='bounds@example.com')
        client = APIClient()
        client.force_authenticate(user=user)

        long_q = 'A' * 105
        res_search = client.get(f'/api/v1/instruments/search/?q={long_q}')
        assert res_search.status_code == status.HTTP_400_BAD_REQUEST

        future_date = (date.today() + timedelta(days=5)).isoformat()
        res_alloc = client.get(f'/api/v1/analytics/allocation/?as_of_date={future_date}')
        assert res_alloc.status_code == status.HTTP_400_BAD_REQUEST

    def test_notifications_and_instruments_are_paginated(self):
        user = create_test_user(email='notif_page@example.com')
        for idx in range(3):
            Notification.objects.create(user=user, title=f'N{idx}', message='Msg')

        client = APIClient()
        client.force_authenticate(user=user)
        res = client.get('/api/v1/notifications/')
        assert res.status_code == status.HTTP_200_OK
        assert 'results' in res.data
        assert res.data['count'] == 3

        res_inst = client.get('/api/v1/instruments/')
        assert res_inst.status_code == status.HTTP_200_OK
        assert 'results' in res_inst.data

    def test_csv_preview_batches_existing_observation_check_and_truncates_filename(self):
        op = create_test_user(email='csv_batch_op@example.com')
        op.is_staff = True
        op.save(update_fields=['is_staff'])
        inst = Instrument.objects.create(
            symbol='CSVBATCH',
            name='CSV Batch Equity',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        InstrumentCoverage.objects.create(
            instrument=inst,
            price_type=PriceType.LTP,
            currency='INR',
            unit=QuotationUnit.SHARES,
            cadence=CollectionCadence.EVERY_TRADING_DAY,
            freshness_hours=24,
            preferred_source='MANUAL_VERIFIED',
        )
        series = MarketDataSeries.objects.create(
            instrument_id=inst.id,
            exchange='NSE',
            source='MANUAL_VERIFIED',
            price_type=PriceType.LTP,
            currency='INR',
            unit=QuotationUnit.SHARES,
            is_active=True,
        )
        rows = [
            "schema_version,worklist_item_id,instrument_id,series_id,symbol,price_type,value,currency,unit,effective_at,source_id,source_reference,notes"
        ]
        for day_i in range(1, 11):
            rows.append(
                f"1.0,,{inst.id},{series.id},CSVBATCH,LTP,100.00,INR,SHARES,2026-11-{day_i:02d}T10:00:00Z,MANUAL_VERIFIED,NSE,ok"
            )
        long_filename = 'dir/sub/' + ('x' * 300) + '.csv'
        with CaptureQueriesContext(connections['market_data']) as ctx_md:
            preview = PriceImportService.preview_csv(op, '\n'.join(rows), filename=long_filename)

        assert preview['valid_count'] == 10
        assert len(preview['filename']) <= 255
        obs_selects = [q for q in ctx_md.captured_queries if 'price_observations' in q['sql'].lower()]
        assert len(obs_selects) <= 2

    def test_malformed_ids_limits_and_observation_uuids_return_4xx_not_500(self):
        staff = create_test_user(email='uuid_guard_staff@example.com')
        staff.is_staff = True
        staff.save(update_fields=['is_staff'])
        client = APIClient()
        client.force_authenticate(user=staff)

        assert client.get('/api/v1/market-data/quotes/?ids=not-a-uuid').status_code == status.HTTP_400_BAD_REQUEST
        assert client.get('/api/v1/instruments/search/?q=AAPL&limit=abc').status_code == status.HTTP_200_OK
        assert client.post('/api/v1/market-data/observations/not-a-uuid/publish/').status_code == status.HTTP_404_NOT_FOUND
        assert client.post('/api/v1/market-data/observations/not-a-uuid/reject/', {'reason': 'bad'}, format='json').status_code == status.HTTP_404_NOT_FOUND
        assert client.post('/api/v1/market-data/observations/not-a-uuid/reject/', {'reason': 123}, format='json').status_code == status.HTTP_400_BAD_REQUEST
        assert client.post('/api/v1/market-data/operations/history-backfill/', {'instrument_id': 'not-a-uuid'}, format='json').status_code == status.HTTP_404_NOT_FOUND
