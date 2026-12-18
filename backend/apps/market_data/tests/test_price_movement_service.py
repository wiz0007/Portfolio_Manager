from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.market_data.models.coverage import PriceType, QuotationUnit
from apps.market_data.models.instrument import AssetClass, Instrument
from apps.market_data.models.observation import ObservationStatus, PriceObservation
from apps.market_data.services.movement_service import MovementStatus, PriceMovementService

User = get_user_model()


@pytest.fixture
def operator_user(db):
    return User.objects.create_user(
        email='operator@example.com',
        password='ValidPassword123!',
        full_name='Price Operator',
        email_verified_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def movement_instrument(db):
    return Instrument.objects.create(
        symbol='TCS',
        name='Tata Consultancy Services',
        asset_class=AssetClass.EQUITY,
        exchange='NSE',
        currency='INR',
        isin='INE467B01029',
        is_active=True,
    )


@pytest.mark.django_db
class TestPriceMovementService:
    """Verifies decimal-safe arithmetic, baseline checks, and unit/currency safety."""

    def test_positive_price_movement_calculation(self, operator_user, movement_instrument):
        t1 = datetime(2026, 11, 15, 10, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc)

        # Prior day observation: 3500.00
        PriceObservation.objects.create(
            instrument=movement_instrument,
            value=Decimal('3500.0000'),
            currency='INR',
            unit=QuotationUnit.UNITS,
            price_type=PriceType.LTP,
            effective_at=t1,
            status=ObservationStatus.PUBLISHED,
            recorded_by=operator_user,
        )

        # Current price: 3850.00 (+350.00, +10.0000%)
        movement = PriceMovementService.calculate_movement(
            instrument=movement_instrument,
            current_price=Decimal('3850.0000'),
            current_dt=t2,
            currency='INR',
            unit=QuotationUnit.UNITS,
        )

        assert movement.status == MovementStatus.CALCULATED
        assert movement.change_amount == Decimal('350.0000')
        assert movement.change_percent == Decimal('10.0000')
        assert movement.previous_price == Decimal('3500.0000')
        assert movement.previous_effective_at == t1

    def test_negative_price_movement_calculation(self, operator_user, movement_instrument):
        t1 = datetime(2026, 11, 15, 10, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc)

        PriceObservation.objects.create(
            instrument=movement_instrument,
            value=Decimal('4000.0000'),
            currency='INR',
            unit=QuotationUnit.UNITS,
            price_type=PriceType.LTP,
            effective_at=t1,
            status=ObservationStatus.PUBLISHED,
            recorded_by=operator_user,
        )

        # Current price: 3800.00 (-200.00, -5.0000%)
        movement = PriceMovementService.calculate_movement(
            instrument=movement_instrument,
            current_price=Decimal('3800.0000'),
            current_dt=t2,
            currency='INR',
            unit=QuotationUnit.UNITS,
        )

        assert movement.status == MovementStatus.CALCULATED
        assert movement.change_amount == Decimal('-200.0000')
        assert movement.change_percent == Decimal('-5.0000')
        assert movement.previous_price == Decimal('4000.0000')

    def test_zero_base_price_handled_safely(self, operator_user, movement_instrument):
        t1 = datetime(2026, 11, 15, 10, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc)

        PriceObservation.objects.create(
            instrument=movement_instrument,
            value=Decimal('0.0000'),
            currency='INR',
            unit=QuotationUnit.UNITS,
            price_type=PriceType.LTP,
            effective_at=t1,
            status=ObservationStatus.PUBLISHED,
            recorded_by=operator_user,
        )

        movement = PriceMovementService.calculate_movement(
            instrument=movement_instrument,
            current_price=Decimal('100.0000'),
            current_dt=t2,
        )

        assert movement.status == MovementStatus.ZERO_BASE
        assert movement.change_amount is None
        assert movement.change_percent is None

    def test_currency_mismatch_rejected(self, operator_user, movement_instrument):
        t1 = datetime(2026, 11, 15, 10, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc)

        PriceObservation.objects.create(
            instrument=movement_instrument,
            value=Decimal('100.0000'),
            currency='USD',
            unit=QuotationUnit.UNITS,
            price_type=PriceType.LTP,
            effective_at=t1,
            status=ObservationStatus.PUBLISHED,
            recorded_by=operator_user,
        )

        movement = PriceMovementService.calculate_movement(
            instrument=movement_instrument,
            current_price=Decimal('110.0000'),
            current_dt=t2,
            currency='INR',
        )

        assert movement.status == MovementStatus.INCOMPATIBLE
        assert movement.change_amount is None
        assert movement.change_percent is None

    def test_missing_previous_observation_returns_unavailable(self, movement_instrument):
        t2 = datetime(2026, 11, 16, 10, 0, tzinfo=timezone.utc)

        movement = PriceMovementService.calculate_movement(
            instrument=movement_instrument,
            current_price=Decimal('1000.0000'),
            current_dt=t2,
        )
        assert movement.status == MovementStatus.UNAVAILABLE
        assert movement.change_amount is None
        assert movement.change_percent is None

    def test_cross_series_compatible_24h_and_30d_metrics_in_directory(self, operator_user, movement_instrument):
        from apps.market_data.models.coverage import CollectionCadence, InstrumentCoverage
        from apps.market_data.models.observation import TrustClass
        from apps.market_data.models.series import MarketDataSeries
        from apps.market_data.services.market_data_service import MarketDataService

        nse_series = MarketDataSeries.objects.using('market_data').create(
            instrument_id=movement_instrument.id,
            exchange='NSE',
            source='NSE_OFFICIAL',
            price_type=PriceType.LTP,
            currency='INR',
            unit=QuotationUnit.SHARES,
            is_active=True,
        )
        yahoo_series = MarketDataSeries.objects.using('market_data').create(
            instrument_id=movement_instrument.id,
            exchange='NSE',
            source='YAHOO_FINANCE_FEED',
            price_type=PriceType.LTP,
            currency='INR',
            unit=QuotationUnit.SHARES,
            is_active=True,
        )
        InstrumentCoverage.objects.using('market_data').update_or_create(
            instrument_id=movement_instrument.id,
            defaults={
                'price_type': PriceType.LTP,
                'cadence': CollectionCadence.EVERY_TRADING_DAY,
                'freshness_hours': 24,
                'grace_period_hours': 48,
                'currency': 'INR',
                'unit': QuotationUnit.SHARES,
                'preferred_source': 'YAHOO_FINANCE_FEED',
            },
        )

        now_dt = datetime.now(timezone.utc)
        t_30d = now_dt - timedelta(days=20)
        t_prev = now_dt - timedelta(days=2)
        t_curr = now_dt - timedelta(hours=6)

        for eff, val, vol in [(t_30d, Decimal('100.00'), 1000), (t_prev, Decimal('110.00'), 2000)]:
            PriceObservation.objects.using('market_data').create(
                series=nse_series,
                instrument=movement_instrument,
                value=val,
                volume=vol,
                currency='INR',
                unit=QuotationUnit.SHARES,
                price_type=PriceType.LTP,
                effective_at=eff,
                source='NSE_OFFICIAL',
                trust_class=TrustClass.VERIFIED_OFFICIAL,
                status=ObservationStatus.PUBLISHED,
                recorded_by=operator_user,
            )

        PriceObservation.objects.using('market_data').create(
            series=yahoo_series,
            instrument=movement_instrument,
            value=Decimal('121.00'),
            volume=3000,
            currency='INR',
            unit=QuotationUnit.SHARES,
            price_type=PriceType.LTP,
            effective_at=t_curr,
            source='YAHOO_FINANCE_FEED',
            trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
            status=ObservationStatus.PUBLISHED,
            recorded_by=operator_user,
        )

        directory = MarketDataService.get_market_directory(asset_class='EQUITY')
        row = next(r for r in directory['results'] if r['symbol'] == 'TCS')
        assert Decimal(row['change_percent']) == Decimal('10.0000')
        assert Decimal(row['change_30d_percent']) == Decimal('21.00')
        assert row['monthly_volume'] == 6000

    def test_equity_sync_covers_all_active_equities_beyond_top_eight(self, db, settings):
        from apps.market_data.adapters import EquityIndexAdapter, NormalizedObservation
        from apps.market_data.services.equity_service import EquityMarketDataService

        settings.MARKET_DATA_PROVIDER_MODE = 'DEVELOPMENT'
        created = []
        for idx in range(12):
            created.append(
                Instrument.objects.create(
                    symbol=f'EQ{idx:02d}',
                    name=f'Equity {idx}',
                    asset_class=AssetClass.EQUITY,
                    exchange='NSE',
                    currency='INR',
                    is_active=True,
                )
            )
        # Also test space-stripped index ticker resolution (NIFTY50 -> ^NSEI)
        nifty = Instrument.objects.create(
            symbol='NIFTY50',
            name='Nifty 50',
            asset_class=AssetClass.INDEX,
            exchange='NSE',
            currency='INR',
            is_active=True,
        )
        assert EquityIndexAdapter()._resolve_ticker(nifty) == '^NSEI'

        class StubAdapter(EquityIndexAdapter):
            def __init__(self):
                self.seen_symbols = []

            def supports(self, instrument):
                return True

            def fetch_history(self, instrument, start_date, end_date):
                self.seen_symbols.append(instrument.symbol)
                return [
                    NormalizedObservation(
                        instrument_id=str(instrument.id),
                        effective_at=datetime.now(timezone.utc) - timedelta(hours=2),
                        price_type=PriceType.LTP,
                        value=Decimal('150.00'),
                        volume=500,
                        currency='INR',
                        unit=QuotationUnit.SHARES,
                        source='YAHOO_FINANCE_FEED',
                    )
                ]

        adapter = StubAdapter()
        res = EquityMarketDataService.sync_prices(adapter=adapter)
        assert res['synced'] == 13
        for inst in created:
            assert inst.symbol in adapter.seen_symbols
        assert 'NIFTY50' in adapter.seen_symbols
