from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.market_data.models import (
    Instrument,
    InstrumentCoverage,
    InstrumentReferenceData,
    MarketDataSeries,
    ObservationStatus,
    PriceObservation,
    PriceType,
)
from apps.market_data.models.instrument import AssetClass
from apps.market_data.models.observation import TrustClass
from apps.market_data.models.provider_mapping import ProviderInstrumentMapping
from apps.market_data.models.reference_data import MarketCapCategory
from apps.market_data.services.crypto_service import CryptoMarketDataService
from apps.market_data.services.equity_service import EquityMarketDataService
from apps.market_data.services.mutual_fund_service import MutualFundMarketDataService

User = get_user_model()


def _create_auth_client():
    user = User.objects.create_user(
        email='analyst@portfoliomanager.local',
        password='StrongPassword123!',
        full_name='Market Analyst',
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db(databases=['default', 'market_data'])
class TestMarketCapSortingAndFiltering:
    def test_crypto_orders_bitcoin_first_and_preserves_stale_market_cap_metadata(self):
        client = _create_auth_client()
        now = timezone.now()

        coins = [
            ('ADA', 'Cardano', Decimal('415000000000.00'), MarketCapCategory.MID_CAP),
            ('BTC', 'Bitcoin', Decimal('81680000000000.00'), MarketCapCategory.LARGE_CAP),
            ('ETH', 'Ethereum', Decimal('15630000000000.00'), MarketCapCategory.LARGE_CAP),
        ]
        for sym, name, mcap, tier in coins:
            inst = Instrument.objects.create(
                symbol=sym, name=name, asset_class=AssetClass.CRYPTO, exchange='CRYPTO', is_active=True
            )
            InstrumentReferenceData.objects.create(
                instrument=inst, market_cap=mcap, market_cap_category=tier
            )
            series = MarketDataSeries.objects.create(
                instrument_id=inst.id, exchange='CRYPTO', source='COINGECKO',
                price_type=PriceType.LTP, currency='INR', is_active=True,
            )
            InstrumentCoverage.objects.create(
                instrument_id=inst.id, price_type=PriceType.LTP, currency='INR',
                preferred_source='COINGECKO', freshness_hours=1, grace_period_hours=2,
            )
            # Older than 1h so PriceResolver marks STALE and sets resolved.notes to freshness warning
            obs_dt = now - timedelta(days=2)
            PriceObservation.objects.create(
                instrument_id=inst.id, series=series, price_type=PriceType.LTP, unit=series.unit,
                value=Decimal('100.00'), currency='INR', effective_at=obs_dt, published_at=obs_dt,
                source='COINGECKO', status=ObservationStatus.PUBLISHED,
                trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
                notes=f'{{"market_cap": "{mcap}", "volume_24h": "999000"}}',
            )

        res = client.get('/api/v1/market-data/directory/?asset_class=CRYPTO')
        assert res.status_code == status.HTTP_200_OK
        symbols = [item['symbol'] for item in res.data['results']]
        assert symbols == ['BTC', 'ETH', 'ADA']
        assert Decimal(res.data['results'][0]['market_cap']) == Decimal('81680000000000.00')
        assert res.data['results'][0]['volume_24h'] == '999000'

        # Filter by market_cap_category
        mid_res = client.get('/api/v1/market-data/directory/?asset_class=CRYPTO&market_cap_category=MID_CAP')
        assert mid_res.status_code == status.HTTP_200_OK
        assert [item['symbol'] for item in mid_res.data['results']] == ['ADA']

        # Overview also puts BTC on top
        ov = client.get('/api/v1/market-data/overview/')
        assert ov.status_code == status.HTTP_200_OK
        assert [item['symbol'] for item in ov.data['cryptocurrencies']] == ['BTC', 'ETH', 'ADA']

    def test_crypto_puts_btc_first_even_when_reference_market_cap_is_missing(self):
        client = _create_auth_client()
        for sym, name in (('ADA', 'Cardano'), ('ETH', 'Ethereum'), ('BTC', 'Bitcoin')):
            Instrument.objects.create(
                symbol=sym, name=name, asset_class=AssetClass.CRYPTO, exchange='CRYPTO', is_active=True
            )

        res = client.get('/api/v1/market-data/directory/?asset_class=CRYPTO')
        assert res.status_code == status.HTTP_200_OK
        assert res.data['results'][0]['symbol'] == 'BTC'

    def test_equities_sort_and_filter_by_market_cap(self):
        client = _create_auth_client()
        equities = [
            ('A_SMALL', 'Alpha Small', Decimal('80000000000.00'), MarketCapCategory.SMALL_CAP),
            ('RELIANCE', 'Reliance Industries', Decimal('16650000000000.00'), MarketCapCategory.LARGE_CAP),
            ('Z_MID', 'Zeta Midcap', Decimal('350000000000.00'), MarketCapCategory.MID_CAP),
        ]
        for sym, name, mcap, tier in equities:
            inst = Instrument.objects.create(
                symbol=sym, name=name, asset_class=AssetClass.EQUITY, exchange='NSE', is_active=True
            )
            InstrumentReferenceData.objects.create(
                instrument=inst, sector='Industrials', market_cap=mcap, market_cap_category=tier
            )

        desc_res = client.get('/api/v1/market-data/directory/?asset_class=EQUITY')
        assert desc_res.status_code == status.HTTP_200_OK
        assert [r['symbol'] for r in desc_res.data['results']] == ['RELIANCE', 'Z_MID', 'A_SMALL']

        asc_res = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&sort=market_cap_asc')
        assert asc_res.status_code == status.HTTP_200_OK
        assert [r['symbol'] for r in asc_res.data['results']] == ['A_SMALL', 'Z_MID', 'RELIANCE']

        alpha_res = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&sort=symbol_asc')
        assert alpha_res.status_code == status.HTTP_200_OK
        assert [r['symbol'] for r in alpha_res.data['results']] == ['A_SMALL', 'RELIANCE', 'Z_MID']

        large_res = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&market_cap_category=LARGE_CAP')
        assert large_res.status_code == status.HTTP_200_OK
        assert [r['symbol'] for r in large_res.data['results']] == ['RELIANCE']

        invalid_sort = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&sort=invalid')
        assert invalid_sort.status_code == status.HTTP_400_BAD_REQUEST

        invalid_cap = client.get('/api/v1/market-data/directory/?asset_class=EQUITY&market_cap_category=MEGA_CAP')
        assert invalid_cap.status_code == status.HTTP_400_BAD_REQUEST

    def test_sync_services_persist_market_caps_without_overwriting_sector(self):
        rel = Instrument.objects.create(
            symbol='RELIANCE', name='Reliance', asset_class=AssetClass.EQUITY, exchange='NSE', is_active=True
        )
        InstrumentReferenceData.objects.create(
            instrument=rel, sector='Energy & Conglomerate', industry='Oil & Gas'
        )
        tcs = Instrument.objects.create(
            symbol='TCS', name='TCS', asset_class=AssetClass.EQUITY, exchange='NSE', is_active=True
        )

        mock_session = MagicMock()
        mock_session.fetch_batch_quotes.return_value = {
            'RELIANCE.NS': {'symbol': 'RELIANCE.NS', 'marketCap': 16651789533184, 'sector': 'Energy'},
            'TCS.NS': {'symbol': 'TCS.NS', 'marketCap': 9010123112448, 'sector': 'Technology'},
        }
        eq_res = EquityMarketDataService.sync_fundamentals(symbols=['RELIANCE', 'TCS'], session=mock_session)
        assert eq_res['resolved'] == 2

        rel.refresh_from_db()
        tcs.refresh_from_db()
        assert rel.reference_data.market_cap == Decimal('16651789533184.00')
        assert rel.reference_data.sector == 'Energy & Conglomerate'
        assert rel.reference_data.market_cap_category == MarketCapCategory.LARGE_CAP
        assert tcs.reference_data.sector == 'Technology'

        # Crypto observation backfill populates reference market_cap too
        CryptoMarketDataService.sync_catalogue([{'id': 'bitcoin', 'symbol': 'BTC', 'name': 'Bitcoin'}])
        btc = Instrument.objects.get(symbol='BTC', asset_class=AssetClass.CRYPTO)
        series = MarketDataSeries.objects.create(
            instrument_id=btc.id, exchange='CRYPTO', source='COINGECKO', price_type=PriceType.LTP, currency='INR'
        )
        now = timezone.now()
        PriceObservation.objects.create(
            instrument_id=btc.id, series=series, price_type=PriceType.LTP, unit=series.unit,
            value=Decimal('8500000.00'), currency='INR', effective_at=now, published_at=now,
            source='COINGECKO', status=ObservationStatus.PUBLISHED,
            trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
            notes='{"market_cap": "88000000000000"}',
        )
        CryptoMarketDataService.sync_market_caps_from_observations()
        btc.refresh_from_db()
        assert btc.reference_data.market_cap == Decimal('88000000000000.00')
        assert btc.reference_data.market_cap_category == MarketCapCategory.LARGE_CAP


@pytest.mark.django_db(databases=['default', 'market_data'])
class TestMutualFundComposition:
    def test_mutual_fund_composition_normalized_and_exposed_only_on_detail(self):
        client = _create_auth_client()
        mf = Instrument.objects.create(
            symbol='122639',
            name='Parag Parikh Flexi Cap Fund - Direct Plan - Growth',
            asset_class=AssetClass.MUTUAL_FUND,
            exchange='AMFI',
            scheme_code='122639',
            isin='INF879O01027',
            is_active=True,
        )
        raw_groww = {
            'fund_house': 'PPFAS Mutual Fund',
            'category': 'Equity',
            'sub_category': 'Flexi Cap',
            'benchmark_name': 'NIFTY 500 TRI',
            'aum': 161562.0,
            'expense_ratio': 0.68,
            'fund_manager': 'Rajeev Thakkar',
            'crisil_rating': 'Very High Risk',
            'holdings': [
                {
                    'company_name': 'HDFC Bank Ltd',
                    'nature_name': 'EQUITY',
                    'sector_name': 'Financial',
                    'instrument_name': 'Equity',
                    'corpus_per': 8.59,
                    'market_value': 13877.7,
                    'portfolio_date': '2026-11-29T18:30:00.000Z',
                },
                {
                    'company_name': '91 Days T-Bill',
                    'nature_name': 'DEBT',
                    'sector_name': None,
                    'instrument_name': 'Treasury Bill',
                    'rating': 'SOV',
                    'corpus_per': 4.10,
                    'market_value': 6624.0,
                    'portfolio_date': '2026-11-29T18:30:00.000Z',
                },
                {
                    'company_name': 'TREPS',
                    'nature_name': 'OTHERS',
                    'sector_name': None,
                    'instrument_name': 'Cash & Equivalents',
                    'corpus_per': 5.80,
                    'market_value': 9370.0,
                    'portfolio_date': '2026-11-29T18:30:00.000Z',
                },
            ],
        }
        comp = MutualFundMarketDataService._normalize_groww_composition(raw_groww)
        assert comp is not None
        assert comp['as_of_date'] == '2026-11-29'
        assert comp['total_holdings'] == 3
        assert comp['holdings'][0]['name'] == 'HDFC Bank Ltd'
        assert [a['name'] for a in comp['asset_allocation']] == ['Equity', 'Cash & Equivalents', 'Debt']
        assert comp['sector_allocation'] == [{'name': 'Financial', 'percentage': 8.59}]

        InstrumentReferenceData.objects.create(
            instrument=mf,
            sector='Equity',
            industry='Flexi Cap',
            details={'composition': comp},
        )
        ProviderInstrumentMapping.objects.create(
            instrument_id=mf.id, provider_name='MFAPI', provider_symbol='122639', is_primary=True
        )

        # Detail endpoint returns full composition
        detail_res = client.get(f'/api/v1/instruments/{mf.id}/')
        assert detail_res.status_code == status.HTTP_200_OK
        assert detail_res.data['composition']['total_holdings'] == 3
        assert detail_res.data['composition']['holdings'][0]['name'] == 'HDFC Bank Ltd'

        # List endpoint trims bulky composition payload
        list_res = client.get('/api/v1/instruments/?asset_class=MUTUAL_FUND')
        assert list_res.status_code == status.HTTP_200_OK
        rows = list_res.data.get('results', list_res.data)
        assert 'composition' not in rows[0]
        assert 'composition' not in (rows[0]['reference_data']['details'] or {})
