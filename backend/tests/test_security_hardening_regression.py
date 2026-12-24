import json
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.db import IntegrityError
from django.test import Client
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APIRequestFactory

from apps.admin_panel.models import AdminLoginRateLimit
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService
from apps.analytics.services.financial_math import CashFlow, FinancialMathEngine, to_decimal
from apps.assets.api.v1.serializers.detail_validators import GoldDetailCreateValidator
from apps.assets.api.v1.serializers.investment import InvestmentCreateSerializer
from apps.assets.api.v1.serializers.transaction_entry import RecordTransactionSerializer
from apps.market_data.models import (
    Instrument,
    InstrumentCoverage,
    InstrumentRequest,
    MarketDataSeries,
    ObservationStatus,
    PriceObservation,
    PriceType,
)
from apps.market_data.models.instrument import AssetClass
from apps.market_data.services import http_security
from apps.market_data.services.import_service import PriceImportService
from apps.market_data.services.worklist_service import sanitize_csv_cell
from apps.portfolios.models import Portfolio
from apps.users.services.email_verification import EmailVerificationService
from apps.users.services.password_reset import PasswordResetService
from apps.valuation.services.calculation.decimal_utils import calculate_ear, quantize_currency
from core.throttling import TrustedProxyScopedRateThrottle

User = get_user_model()


@pytest.mark.django_db
class TestSecurityHardeningAuthAndAdmin:
    def test_auth_post_endpoints_enforce_csrf_in_browser_mode(self):
        browser = Client(enforce_csrf_checks=True)
        resp_login = browser.post(
            '/api/v1/auth/login/',
            data=json.dumps({'email': 'nobody@example.com', 'password': 'ValidPassword123!'}),
            content_type='application/json',
        )
        assert resp_login.status_code == status.HTTP_403_FORBIDDEN

        resp_register = browser.post(
            '/api/v1/auth/register/',
            data=json.dumps({
                'full_name': 'Csrf User',
                'email': 'csrfuser@example.com',
                'password': 'ValidPassword123!',
                'password_confirmation': 'ValidPassword123!',
            }),
            content_type='application/json',
        )
        assert resp_register.status_code == status.HTTP_403_FORBIDDEN

        resp_verify = browser.post(
            '/api/v1/auth/verify-email/',
            data=json.dumps({'token': 'bad-token'}),
            content_type='application/json',
        )
        assert resp_verify.status_code == status.HTTP_403_FORBIDDEN

    def test_login_per_account_brute_force_lockout_blocks_across_ips(self, settings):
        cache.clear()
        settings.REST_FRAMEWORK = {
            **settings.REST_FRAMEWORK,
            'DEFAULT_THROTTLE_RATES': {**settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'], 'auth': '100/minute'},
        }
        User.objects.create_user(
            email='victim@example.com',
            password='ValidPassword123!',
            full_name='Victim User',
        )
        client = APIClient()
        for idx in range(10):
            res = client.post(
                '/api/v1/auth/login/',
                {'email': 'victim@example.com', 'password': 'WrongPassword999!'},
                format='json',
                REMOTE_ADDR=f'198.51.100.{idx + 1}',
            )
            assert res.status_code == status.HTTP_400_BAD_REQUEST

        blocked = client.post(
            '/api/v1/auth/login/',
            {'email': 'VICTIM@example.com', 'password': 'ValidPassword123!'},
            format='json',
            REMOTE_ADDR='203.0.113.99',
        )
        assert blocked.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked.json()['code'] == 'account_rate_limited'

    def test_trusted_proxy_throttle_blocks_xff_spoof_when_configured(self, settings):
        settings.ADMIN_TRUSTED_PROXIES = ('10.0.0.0/8',)
        factory = APIRequestFactory()
        throttle = TrustedProxyScopedRateThrottle()

        # Untrusted REMOTE_ADDR cannot spoof X-Forwarded-For
        untrusted_req = factory.post(
            '/api/v1/auth/login/',
            HTTP_X_FORWARDED_FOR='8.8.8.8, 1.1.1.1',
            REMOTE_ADDR='203.0.113.42',
        )
        assert throttle.get_ident(untrusted_req) == '203.0.113.42'

        # Trusted proxy strips right-most trusted hops and recovers real client IP
        proxied_req = factory.post(
            '/api/v1/auth/login/',
            HTTP_X_FORWARDED_FOR='9.9.9.9, 198.51.100.7, 10.0.0.5',
            REMOTE_ADDR='10.0.0.1',
        )
        assert throttle.get_ident(proxied_req) == '198.51.100.7'

    def test_openapi_schema_and_docs_require_admin_staff(self):
        anon = APIClient()
        assert anon.get('/api/schema/').status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)
        assert anon.get('/api/docs/').status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)

        regular_user = User.objects.create_user(
            email='regular_schema@example.com',
            password='ValidPassword123!',
            full_name='Regular User',
            email_verified_at=timezone.now(),
        )
        user_client = APIClient()
        user_client.force_authenticate(user=regular_user)
        assert user_client.get('/api/schema/').status_code == status.HTTP_403_FORBIDDEN
        assert user_client.get('/api/docs/').status_code == status.HTTP_403_FORBIDDEN

    def test_case_insensitive_email_uniqueness_constraint(self):
        User.objects.create_user(
            email='CaseTest@Example.com',
            password='ValidPassword123!',
            full_name='Case One',
        )
        with pytest.raises(IntegrityError):
            User.objects.create(
                email='casetest@example.com',
                full_name='Case Two',
            )

    def test_admin_rate_limit_handles_overlong_email_without_data_error(self):
        overlong_email = ('a' * 280) + '@example.com'
        AdminLoginRateLimitService.record_failure(
            client_ip='192.0.2.55',
            submitted_email=overlong_email,
        )
        assert AdminLoginRateLimit.objects.filter(bucket_key__startswith='email_sha256:').exists()

    def test_expired_deletion_cooldown_blocked_across_admin_verify_and_reset(self, settings):
        past = timezone.now() - timedelta(minutes=5)
        user = User.objects.create_user(
            email='expired_del@example.com',
            password='ValidPassword123!',
            full_name='Expired User',
            is_staff=True,
            is_active=True,
            deletion_requested_at=past - timedelta(hours=24),
            deletion_scheduled_for=past,
        )
        token = EmailVerificationService.generate_token(user)
        uid, reset_token = PasswordResetService.generate_reset_credentials(user)
        settings.ADMIN_ALLOWED_EMAILS = ('expired_del@example.com',)
        AdminAllowlistService.bootstrap_entry(email='expired_del@example.com', enable=True)

        assert AdminAuthorizationService.authorize_admin(user) == (False, 'INACTIVE_ACCOUNT')
        assert EmailVerificationService.verify_token(token)[0] is False
        assert PasswordResetService.validate_reset_token(uid, reset_token) is None

    def test_observability_health_sets_private_no_store_cache_headers(self, settings):
        settings.ADMIN_ALLOWED_EMAILS = ('obs_admin@example.com',)
        AdminAllowlistService.bootstrap_entry(email='obs_admin@example.com', enable=True)
        admin = User.objects.create_user(
            email='obs_admin@example.com',
            password='ValidPassword123!',
            full_name='Obs Admin',
            is_staff=True,
            is_superuser=True,
            email_verified_at=timezone.now(),
        )
        client = APIClient()
        client.force_authenticate(user=admin)
        res = client.get('/api/v1/health/observability/')
        assert res.status_code == status.HTTP_200_OK
        assert res.headers.get('Cache-Control') == 'private, no-store, max-age=0'
        assert res.headers.get('Pragma') == 'no-cache'


@pytest.mark.django_db(databases='__all__')
class TestSecurityHardeningMarketAndFinancials:
    def test_unprivileged_user_cannot_create_observation_or_auto_create_series(self):
        user = User.objects.create_user(
            email='normal_obs@example.com',
            password='ValidPassword123!',
            full_name='Normal User',
            email_verified_at=timezone.now(),
        )
        inst = Instrument.objects.create(
            symbol='GUARDTEST',
            name='Guard Test Corp',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        client = APIClient()
        client.force_authenticate(user=user)
        res = client.post(
            '/api/v1/market-data/observations/',
            {
                'instrument': str(inst.id),
                'price_type': 'LTP',
                'value': '125.5000',
                'currency': 'INR',
                'unit': 'SHARES',
                'effective_at': timezone.now().isoformat(),
                'source': 'MALICIOUS_SOURCE',
            },
            format='json',
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert MarketDataSeries.objects.using('market_data').filter(instrument_id=inst.id).count() == 0

    def test_price_observation_correction_fields_are_read_only_on_create(self):
        op_group, _ = Group.objects.get_or_create(name='MarketDataOperator')
        operator = User.objects.create_user(
            email='op_ro@example.com',
            password='ValidPassword123!',
            full_name='Operator RO',
            email_verified_at=timezone.now(),
        )
        operator.groups.add(op_group)
        inst = Instrument.objects.create(
            symbol='ROTEST',
            name='ReadOnly Test',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        forged_parent = PriceObservation.objects.using('market_data').create(
            instrument=inst,
            price_type=PriceType.LTP,
            value=Decimal('100.0000'),
            currency='INR',
            effective_at=timezone.now() - timedelta(days=1),
            source='MANUAL',
            status=ObservationStatus.PUBLISHED,
        )
        client = APIClient()
        client.force_authenticate(user=operator)
        res = client.post(
            '/api/v1/market-data/observations/',
            {
                'instrument': str(inst.id),
                'price_type': 'LTP',
                'value': '110.0000',
                'currency': 'INR',
                'unit': 'SHARES',
                'effective_at': timezone.now().isoformat(),
                'source': 'MANUAL',
                'correction_of': str(forged_parent.id),
                'correction_reason': 'forged lineage',
            },
            format='json',
        )
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data['correction_of'] is None
        assert res.data['correction_reason'] == ''

    def test_instrument_request_approve_blocks_reapproval_and_collision_orphan_coverage(self):
        pub_group, _ = Group.objects.get_or_create(name='MarketDataPublisher')
        publisher = User.objects.create_user(
            email='pub_state@example.com',
            password='ValidPassword123!',
            full_name='Publisher State',
            email_verified_at=timezone.now(),
        )
        publisher.groups.add(pub_group)
        requester = User.objects.create_user(
            email='req_user@example.com',
            password='ValidPassword123!',
            full_name='Requester',
            email_verified_at=timezone.now(),
        )
        req1 = InstrumentRequest.objects.create(
            user=requester,
            raw_name='Uniq Stock Ltd',
            asset_class=AssetClass.EQUITY,
            symbol='UNIQSTK',
            exchange='NSE',
        )
        req2 = InstrumentRequest.objects.create(
            user=requester,
            raw_name='Uniq Stock Dup',
            asset_class=AssetClass.EQUITY,
            symbol='UNIQSTK',
            exchange='NSE',
        )
        client = APIClient()
        client.force_authenticate(user=publisher)
        payload = {
            'symbol': 'UNIQSTK',
            'name': 'Uniq Stock Limited',
            'asset_class': 'EQUITY',
            'exchange': 'NSE',
            'currency': 'INR',
            'isin': 'INE999Z01011',
        }
        r1 = client.post(f'/api/v1/market-data/requests/{req1.id}/approve/', payload, format='json')
        assert r1.status_code == status.HTTP_201_CREATED

        # Re-approval blocked with 400
        r_again = client.post(f'/api/v1/market-data/requests/{req1.id}/approve/', payload, format='json')
        assert r_again.status_code == status.HTTP_400_BAD_REQUEST

        # Duplicate symbol collision returns 409 without creating extra InstrumentCoverage
        cov_before = InstrumentCoverage.objects.using('market_data').count()
        r_dup = client.post(f'/api/v1/market-data/requests/{req2.id}/approve/', payload, format='json')
        assert r_dup.status_code == status.HTTP_409_CONFLICT
        assert InstrumentCoverage.objects.using('market_data').count() == cov_before

    def test_market_health_hides_metadata_from_non_operators(self):
        cache.clear()
        user = User.objects.create_user(
            email='health_user@example.com',
            password='ValidPassword123!',
            full_name='Health User',
            email_verified_at=timezone.now(),
        )
        client = APIClient()
        client.force_authenticate(user=user)
        res = client.get('/api/v1/market-data/health/')
        assert res.status_code == status.HTTP_200_OK
        assert len(res.data) >= 1
        assert all('metadata' not in entry for entry in res.data)

    def test_http_security_ssrf_and_strict_json_guards(self):
        with pytest.raises(ValueError):
            http_security.validate_outbound_url('http://api.coingecko.com/api/v3/ping', allowed_hosts=('api.coingecko.com',))
        with pytest.raises(ValueError):
            http_security.validate_outbound_url('https://169.254.169.254/latest/meta-data/')
        with pytest.raises(ValueError):
            http_security.validate_outbound_url('https://evil.example.com/data', allowed_hosts=('api.coingecko.com',))
        with pytest.raises(ValueError):
            http_security.safe_quote_segment('../admin')
        with pytest.raises(ValueError):
            http_security.loads_strict_json('{"price": NaN}')
        with pytest.raises(ValueError):
            http_security.loads_strict_json('{"price": Infinity}')

    def test_csv_import_and_export_formula_neutralization(self):
        assert sanitize_csv_cell('=CMD|calc') == "'=CMD|calc"
        assert sanitize_csv_cell('foo\n=CMD') == 'foo =CMD'

        user = User.objects.create_user(
            email='csv_op@example.com',
            password='ValidPassword123!',
            full_name='CSV Operator',
            email_verified_at=timezone.now(),
        )
        csv_body = (
            'schema_version,instrument_id,price_type,value,currency,unit,effective_at,source_reference,notes\n'
            f'1.0,not-a-uuid,LTP,100.00,INR,SHARES,{timezone.now().isoformat()},+=cmd|calc,++=1+1\n'
        )
        preview = PriceImportService.preview_csv(user, csv_body, 'evil.csv')
        assert preview['error_count'] == 1
        raw_err = preview['errors'][0]['raw_data']
        assert not raw_err['source_reference'].startswith(('=', '+', '-', '@'))
        assert not raw_err['notes'].startswith(('=', '+', '-', '@'))

    def test_financial_validators_reject_malformed_decimals_negatives_and_overflow(self):
        gold_val = GoldDetailCreateValidator(data={'purity': 'invalidK', 'weight_grams': '10', 'purchase_price': '5000'})
        assert not gold_val.is_valid()
        assert 'purity_karat' in gold_val.errors

        tx_ser = RecordTransactionSerializer(data={
            'transaction_type': 'BUY',
            'transaction_date': '1899-12-31',
            'units': '5',
            'price_per_unit': '100',
            'fees': '-10',
        })
        assert not tx_ser.is_valid()
        assert 'transaction_date' in tx_ser.errors
        assert 'fees' in tx_ser.errors

        assert to_decimal(float('nan')) == Decimal('0.00')
        assert to_decimal(Decimal('Infinity')) == Decimal('0.00')
        assert FinancialMathEngine.calculate_cagr(
            Decimal('100'), Decimal('200'), date(2020, 1, 1), date(2024, 1, 1)
        ) is not None
        # XIRR with huge date gap handles overflow safely without uncaught exception
        _rate, st = FinancialMathEngine.calculate_xirr([
            CashFlow(date(1900, 1, 1), Decimal('-1000')),
            CashFlow(date(2026, 1, 1), Decimal('2000')),
        ])
        assert st in ('SUCCESS', 'NON_CONVERGENT')
        assert quantize_currency('123.456') == Decimal('123.46')
        assert calculate_ear(Decimal('8.00'), 4) > Decimal('8.00')

    def test_investment_create_strips_unvalidated_detail_keys(self):
        user = User.objects.create_user(
            email='inv_sec@example.com',
            password='ValidPassword123!',
            full_name='Inv Security',
            email_verified_at=timezone.now(),
        )
        portfolio = Portfolio.objects.create(user=user, name='Sec Portfolio', base_currency='INR')
        req = APIRequestFactory().post('/api/v1/investments/')
        req.user = user
        ser = InvestmentCreateSerializer(
            data={
                'portfolio': str(portfolio.id),
                'category': 'equity',
                'asset_type': 'equity_share',
                'currency': 'INR',
                'details': {
                    'company_name': 'Infosys',
                    'symbol': 'INFY',
                    'quantity': '10',
                    'purchase_price': '1500',
                    'unexpected_injected_key': 'evil_payload',
                },
            },
            context={'request': req},
        )
        assert ser.is_valid(), ser.errors
        assert 'unexpected_injected_key' not in ser._validated_details
        inv = ser.save()
        assert inv.display_name == 'Infosys (INFY)'
