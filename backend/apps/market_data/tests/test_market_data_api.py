from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.market_data.models.instrument import AssetClass, Instrument
from apps.market_data.models.reference_data import (
    InstrumentReferenceData,
    MarketCapCategory,
)
from apps.market_data.providers.registry import ProviderUnavailableError, provider_registry

User = get_user_model()


@pytest.fixture
def auth_client():
    user = User.objects.create_user(
        email='trader@portfoliomanager.local',
        password='StrongPassword123!',
        full_name='Market Trader',
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return client, user


@pytest.fixture
def sample_instruments():
    # Equities
    reliance = Instrument.objects.create(
        symbol='RELIANCE',
        name='Reliance Industries Ltd.',
        asset_class=AssetClass.EQUITY,
        exchange='NSE',
        currency='INR',
        isin='INE002A01018',
        is_active=True,
    )
    InstrumentReferenceData.objects.create(
        instrument=reliance,
        sector='Energy',
        industry='Oil & Gas',
        market_cap_category=MarketCapCategory.LARGE_CAP,
    )

    tcs = Instrument.objects.create(
        symbol='TCS',
        name='Tata Consultancy Services Ltd.',
        asset_class=AssetClass.EQUITY,
        exchange='NSE',
        currency='INR',
        isin='INE467B01029',
        is_active=True,
    )

    # Mutual fund
    ppfas = Instrument.objects.create(
        symbol='122639',
        name='Parag Parikh Flexi Cap Fund - Direct Plan - Growth',
        asset_class=AssetClass.MUTUAL_FUND,
        exchange='AMFI',
        currency='INR',
        isin='INF879O01018',
        is_active=True,
    )

    # Index
    nifty = Instrument.objects.create(
        symbol='NIFTY50',
        name='NIFTY 50 Index',
        asset_class=AssetClass.INDEX,
        exchange='NSE',
        currency='INR',
        is_active=True,
    )

    # Inactive instrument
    inactive = Instrument.objects.create(
        symbol='DELISTED',
        name='Old Delisted Corp',
        asset_class=AssetClass.EQUITY,
        exchange='BSE',
        is_active=False,
    )

    return {
        'reliance': reliance,
        'tcs': tcs,
        'ppfas': ppfas,
        'nifty': nifty,
        'inactive': inactive,
    }


@pytest.mark.django_db
class TestInstrumentAPI:
    """Tests corresponding to INS-001, INS-002, INS-003."""

    def test_unauthenticated_instruments_access_rejected(self):
        client = APIClient()
        response = client.get('/api/v1/instruments/')
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_ins_001_list_and_filter_instruments(self, auth_client, sample_instruments):
        client, _ = auth_client

        # List all active instruments
        response = client.get('/api/v1/instruments/?is_active=true')
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get('results', response.data) if isinstance(response.data, dict) else response.data
        symbols = [item['symbol'] for item in results]
        assert 'RELIANCE' in symbols
        assert 'TCS' in symbols
        assert '122639' in symbols
        assert 'DELISTED' not in symbols

        # Filter by asset class
        response = client.get('/api/v1/instruments/?asset_class=MUTUAL_FUND')
        assert response.status_code == status.HTTP_200_OK
        mf_results = response.data.get('results', response.data) if isinstance(response.data, dict) else response.data
        assert len(mf_results) == 1
        assert mf_results[0]['symbol'] == '122639'

        # Filter by exchange
        response = client.get('/api/v1/instruments/?exchange=AMFI')
        assert response.status_code == status.HTTP_200_OK
        ex_results = response.data.get('results', response.data) if isinstance(response.data, dict) else response.data
        assert len(ex_results) == 1
        assert ex_results[0]['exchange'] == 'AMFI'

    def test_ins_002_fuzzy_search_instruments(self, auth_client, sample_instruments):
        client, _ = auth_client

        # Search by symbol
        response = client.get('/api/v1/instruments/search/?q=RELI')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        assert response.data[0]['symbol'] == 'RELIANCE'

        # Search by company name
        response = client.get('/api/v1/instruments/search/?q=Consultancy')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        assert response.data[0]['symbol'] == 'TCS'

        # Search by ISIN
        response = client.get('/api/v1/instruments/search/?q=INF879O01018')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]['symbol'] == '122639'

        # Blank search returns empty list
        response = client.get('/api/v1/instruments/search/?q=')
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_ins_003_retrieve_instrument_detail_with_reference_data(self, auth_client, sample_instruments):
        client, _ = auth_client
        inst = sample_instruments['reliance']

        response = client.get(f'/api/v1/instruments/{inst.id}/')
        assert response.status_code == status.HTTP_200_OK
        data = response.data
        assert data['id'] == str(inst.id)
        assert data['symbol'] == 'RELIANCE'
        assert data['reference_data'] is not None
        assert data['reference_data']['sector'] == 'Energy'
        assert data['reference_data']['market_cap_category'] == 'LARGE_CAP'


@pytest.mark.django_db
class TestMarketDataAPI:
    """Tests corresponding to MKT-001, MKT-002, MKT-003, MKT-004."""

    def test_mkt_001_latest_quote_single_and_bulk(self, auth_client, sample_instruments):
        from django.utils import timezone

        from apps.market_data.models import (
            MarketDataSeries,
            ObservationStatus,
            PriceObservation,
            PriceType,
        )
        from apps.market_data.models.observation import TrustClass

        client, _ = auth_client
        reliance = sample_instruments['reliance']
        series = MarketDataSeries.objects.create(
            instrument_id=reliance.id,
            exchange='NSE',
            source='YAHOO_FINANCE_FEED',
            price_type=PriceType.CLOSE,
            currency='INR',
            is_active=True,
        )
        PriceObservation.objects.create(
            instrument_id=reliance.id,
            series=series,
            price_type=PriceType.CLOSE,
            unit=series.unit,
            value=Decimal('1350.2500'),
            currency='INR',
            effective_at=timezone.now() - timedelta(hours=2),
            published_at=timezone.now() - timedelta(hours=1),
            source='YAHOO_FINANCE_FEED',
            status=ObservationStatus.PUBLISHED,
            trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
            is_synthetic=False,
        )

        # Single quote retrieval returns real published observation (no synthetic fallback)
        response = client.get(f'/api/v1/market-data/quotes/{reliance.id}/')
        assert response.status_code == status.HTTP_200_OK
        data = response.data
        assert data['symbol'] == 'RELIANCE'
        assert Decimal(data['price']) == Decimal('1350.2500')
        assert data['is_synthetic'] is False
        assert data['provider'] == 'YAHOO_FINANCE_FEED'

        # Unpriced instrument (TCS) returns null price rather than synthetic DEMO fallback
        response = client.get('/api/v1/market-data/quotes/?symbols=RELIANCE,TCS')
        assert response.status_code == status.HTTP_200_OK
        assert 'RELIANCE' in response.data
        assert 'TCS' in response.data
        assert Decimal(response.data['RELIANCE']['price']) == Decimal('1350.2500')
        assert response.data['TCS']['price'] is None
        assert response.data['TCS']['provider'] == 'NONE'
        assert response.data['TCS']['is_synthetic'] is False

        # Non-existent instrument ID returns 404
        response = client.get('/api/v1/market-data/quotes/00000000-0000-0000-0000-000000000000/')
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_mkt_002_historical_timeseries_retrieval(self, auth_client, sample_instruments):
        from django.utils import timezone

        from apps.market_data.models import (
            MarketDataSeries,
            ObservationStatus,
            PriceObservation,
            PriceType,
        )
        from apps.market_data.models.observation import TrustClass

        client, _ = auth_client
        tcs = sample_instruments['tcs']
        reliance = sample_instruments['reliance']

        # Instrument without observations returns empty history (never synthetic demo data)
        empty_res = client.get(f'/api/v1/market-data/history/{reliance.id}/?days=15&interval=1D')
        assert empty_res.status_code == status.HTTP_200_OK
        assert empty_res.data == []

        series = MarketDataSeries.objects.create(
            instrument_id=tcs.id,
            exchange='NSE',
            source='YAHOO_FINANCE_FEED',
            price_type=PriceType.CLOSE,
            currency='INR',
            is_active=True,
        )
        now = timezone.now()
        for idx in range(1, 6):
            obs_time = now - timedelta(days=idx)
            PriceObservation.objects.create(
                instrument_id=tcs.id,
                series=series,
                price_type=PriceType.CLOSE,
                unit=series.unit,
                value=Decimal('3900.0000') + Decimal(idx * 10),
                currency='INR',
                effective_at=obs_time,
                published_at=obs_time,
                source='YAHOO_FINANCE_FEED',
                status=ObservationStatus.PUBLISHED,
                trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
                is_synthetic=False,
            )

        # Request 15 days of history returns real verified points
        response = client.get(f'/api/v1/market-data/history/{tcs.id}/?days=15&interval=1D')
        assert response.status_code == status.HTTP_200_OK
        points = response.data
        assert len(points) == 5
        for p in points:
            assert 'timestamp' in p
            assert Decimal(p['price']) > 0
            assert p['is_synthetic'] is False

    def test_mkt_003_provider_registry_resolution(self, sample_instruments):
        reliance = sample_instruments['reliance']
        ppfas = sample_instruments['ppfas']

        prov_ppfas = provider_registry.get_provider_for_instrument(ppfas)
        assert prov_ppfas.provider_name in ['MFAPI', 'AMFI']

        with pytest.raises(ProviderUnavailableError):
            provider_registry.get_provider_for_instrument(reliance)

        # Provider list excludes DEMO and keeps real providers
        providers = provider_registry.list_providers()
        names = [p['name'] for p in providers]
        assert 'DEMO' not in names
        assert 'AMFI' in names
        assert 'TRUEDATA' in names
        assert 'COINGECKO' in names
        assert 'MFAPI' in names

    def test_mkt_004_provider_health_check_api(self, auth_client):
        client, _ = auth_client
        response = client.get('/api/v1/market-data/health/')
        assert response.status_code == status.HTTP_200_OK
        reports = {r['name']: r for r in response.data}
        assert 'DEMO' not in reports
        assert 'MFAPI' in reports
        assert 'COINGECKO' in reports
        assert 'TRUEDATA' in reports
        assert reports['TRUEDATA']['mode'] == 'PENDING_CREDENTIALS'

    def test_market_overview_endpoint(self, auth_client, sample_instruments):
        client, _ = auth_client
        response = client.get('/api/v1/market-data/overview/')
        assert response.status_code == status.HTTP_200_OK
        data = response.data
        assert 'indices' in data
        assert 'equities' in data
        assert 'mutual_funds' in data
        assert 'cryptocurrencies' in data
        assert 'movers' in data
        assert set(data['movers'].keys()) == {'1D', '1W', '1M'}
        assert 'counts' in data
        assert data['counts']['EQUITY'] == 2
        assert data['counts']['MUTUAL_FUND'] == 1
        assert data['counts']['INDEX'] == 1
        assert data['is_demo_mode'] is False
        assert data['demo_notice'] == ''

    def test_market_directory_pagination_filtering_and_movers(self, auth_client, sample_instruments):
        from django.utils import timezone

        from apps.market_data.models import (
            MarketDataSeries,
            ObservationStatus,
            PriceObservation,
            PriceType,
        )
        from apps.market_data.models.observation import TrustClass

        client, _ = auth_client
        reliance = sample_instruments['reliance']
        series = MarketDataSeries.objects.create(
            instrument_id=reliance.id,
            exchange='NSE',
            source='YAHOO_FINANCE_FEED',
            price_type=PriceType.CLOSE,
            currency='INR',
            is_active=True,
        )
        now = timezone.now()
        for days_ago, val, vol in ((20, '1200.00', 100000), (6, '1300.00', 150000), (1, '1350.00', 200000), (0, '1410.00', 250000)):
            dt = now - timedelta(days=days_ago, hours=1)
            PriceObservation.objects.create(
                instrument_id=reliance.id,
                series=series,
                price_type=PriceType.CLOSE,
                unit=series.unit,
                value=Decimal(val),
                high_price=Decimal(val) + Decimal('15.00'),
                low_price=Decimal(val) - Decimal('10.00'),
                volume=vol,
                currency='INR',
                effective_at=dt,
                published_at=dt,
                source='YAHOO_FINANCE_FEED',
                status=ObservationStatus.PUBLISHED,
                trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
                is_synthetic=False,
            )

        # Page 1 of EQUITY (total=2: RELIANCE, TCS)
        page1 = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&page=1&page_size=1')
        assert page1.status_code == status.HTTP_200_OK
        assert page1.data['total'] == 2
        assert page1.data['total_pages'] == 2
        assert page1.data['has_next'] is True
        assert len(page1.data['results']) == 1
        rel_row = page1.data['results'][0]
        assert rel_row['symbol'] == 'RELIANCE'
        assert rel_row['monthly_volume'] == 700000
        assert Decimal(rel_row['change_30d_percent']) > 0
        assert rel_row['sector'] == 'Energy'

        # Page 2 returns TCS
        page2 = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&page=2&page_size=1')
        assert page2.status_code == status.HTTP_200_OK
        assert page2.data['results'][0]['symbol'] == 'TCS'

        # INDEX directory works
        idx_res = client.get('/api/v1/market-data/directory/?asset_class=INDEX&page=1&page_size=10')
        assert idx_res.status_code == status.HTTP_200_OK
        assert idx_res.data['results'][0]['symbol'] == 'NIFTY50'

        # Search filtering inside directory
        search_res = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&search=Consultancy')
        assert search_res.status_code == status.HTTP_200_OK
        assert search_res.data['total'] == 1
        assert search_res.data['results'][0]['symbol'] == 'TCS'

        # Invalid asset class rejected with 400
        bad_res = client.get('/api/v1/market-data/directory/?asset_class=INVALID')
        assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

        # Overview movers include RELIANCE across 1D, 1W, 1M
        ov_res = client.get('/api/v1/market-data/overview/')
        assert ov_res.status_code == status.HTTP_200_OK
        assert any(m['symbol'] == 'RELIANCE' for m in ov_res.data['movers']['1D'])
        assert any(m['symbol'] == 'RELIANCE' for m in ov_res.data['movers']['1W'])
        assert any(m['symbol'] == 'RELIANCE' for m in ov_res.data['movers']['1M'])

    def test_mutual_funds_search_endpoint(self, auth_client, sample_instruments):
        client, _ = auth_client
        response = client.get('/api/v1/instruments/mutual-funds/search/?q=Parag')
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) >= 1
        assert response.data[0]['symbol'] == '122639'

        response_filtered = client.get('/api/v1/instruments/mutual-funds/search/?plan_type=DIRECT')
        assert response_filtered.status_code == status.HTTP_200_OK
        assert any(item['symbol'] == '122639' for item in response_filtered.data)

    def test_history_with_existing_real_series_does_not_fallback_to_synthetic(self, auth_client):
        """
        Regression: When an instrument has a real MarketDataSeries whose observations
        fall outside the requested window (e.g. 1W), the API returns points == [].
        """
        from django.utils import timezone

        from apps.market_data.models import (
            MarketDataSeries,
            ObservationStatus,
            PriceObservation,
            PriceType,
        )
        from apps.market_data.models.observation import TrustClass

        client, _ = auth_client
        inst = Instrument.objects.create(
            symbol='REAL20M',
            name='Real 20 Microns Test',
            asset_class=AssetClass.EQUITY,
            exchange='NSE',
            currency='INR',
        )
        series = MarketDataSeries.objects.create(
            instrument_id=inst.id,
            exchange='NSE',
            source='YAHOO_FINANCE_FEED',
            price_type=PriceType.CLOSE,
            currency='INR',
            is_active=True,
        )
        PriceObservation.objects.create(
            instrument_id=inst.id,
            series=series,
            price_type=PriceType.CLOSE,
            unit=series.unit,
            value=Decimal('176.6700'),
            currency='INR',
            effective_at=timezone.now() - timedelta(days=20),
            published_at=timezone.now() - timedelta(days=20),
            source='YAHOO_FINANCE_FEED',
            status=ObservationStatus.PUBLISHED,
            trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
            is_synthetic=False,
        )

        response = client.get(f'/api/v1/market-data/history/{inst.id}/?period=1W')
        assert response.status_code == status.HTTP_200_OK
        assert response.data['points'] == []
        assert response.data['series_id'] == str(series.id)

