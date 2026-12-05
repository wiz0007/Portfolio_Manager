"""Equity and ETF market data synchronization service."""
import logging
from datetime import timedelta
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.market_data.adapters import EquityIndexAdapter, NormalizedObservation
from apps.market_data.models.coverage import (
    CollectionCadence,
    InstrumentCoverage,
)
from apps.market_data.models.instrument import AssetClass, Instrument
from apps.market_data.models.observation import (
    ObservationStatus,
    PriceObservation,
)
from apps.market_data.models.series import MarketDataSeries
from apps.market_data.providers.registry import provider_registry
from apps.market_data.services.system_publisher import SystemPublisher

logger = logging.getLogger(__name__)
MARKET_TZ = ZoneInfo('Asia/Kolkata')


class EquityMarketDataService:
    """
    Synchronizes daily/latest market prices for listed equities and ETFs via
    the configured market-data provider or permitted secondary equity adapter.

    Failures are isolated per instrument and never fabricated on error.
    """

    @classmethod
    def sync_prices(
        cls,
        symbols: Optional[List[str]] = None,
        adapter: Optional[EquityIndexAdapter] = None,
        publisher=None,
    ) -> Dict[str, Any]:
        """Fetch latest equity prices idempotently and publish valid observations."""
        if not getattr(settings, 'EQUITY_FEED_ENABLED', True):
            return {
                'synced': 0,
                'skipped': 0,
                'errors': ['Equity market data feed is disabled in settings.'],
            }

        qs = Instrument.objects.using('default').filter(
            asset_class=AssetClass.EQUITY,
            is_active=True,
        ).order_by('symbol')
        if symbols:
            normalized = [str(s).upper().strip() for s in symbols if str(s).strip()]
            qs = qs.filter(symbol__in=normalized)
        else:
            from apps.assets.models.investment import Investment
            held_ids = list(
                Investment.objects.using('default')
                .filter(is_active=True, instrument_id__isnull=False)
                .values_list('instrument_id', flat=True)
                .distinct()
            )
            if held_ids:
                qs = qs.filter(id__in=held_ids)
            else:
                qs = qs[:50]

        instruments = list(qs)
        if not instruments:
            return {'synced': 0, 'skipped': 0, 'errors': []}

        pub = publisher or SystemPublisher()
        eq_adapter = adapter or EquityIndexAdapter()
        today = timezone.now().astimezone(MARKET_TZ).date()
        lookback_start = today - timedelta(days=7)

        mode = getattr(settings, 'MARKET_DATA_PROVIDER_MODE', 'DEMO').upper()
        truedata = provider_registry.get('TRUEDATA')
        use_truedata = (
            mode == 'PRODUCTION'
            and truedata is not None
            and getattr(truedata, 'is_implemented', False)
        )

        synced = 0
        skipped = 0
        errors: List[str] = []

        for instrument in instruments:
            try:
                latest_obs: Optional[NormalizedObservation] = None

                if use_truedata:
                    quote = truedata.get_quote(instrument)
                    if quote and quote.price is not None and quote.price > 0:
                        latest_obs = NormalizedObservation(
                            instrument_id=str(instrument.id),
                            effective_at=quote.timestamp,
                            price_type='LTP',
                            value=quote.price,
                            open_price=quote.open_price,
                            high_price=quote.high_price,
                            low_price=quote.low_price,
                            volume=quote.volume,
                            currency=quote.currency or instrument.currency or 'INR',
                            source=quote.provider or 'TRUEDATA',
                            source_reference=instrument.symbol,
                            is_synthetic=False,
                        )
                else:
                    if not eq_adapter.supports(instrument):
                        skipped += 1
                        continue
                    observations = eq_adapter.fetch_history(instrument, lookback_start, today)
                    valid = [
                        obs for obs in observations
                        if obs.value is not None and obs.value > 0
                    ]
                    if not valid:
                        logger.warning("Equity sync: no valid observations returned for %s", instrument.symbol)
                        errors.append(f"{instrument.symbol}: No data returned by provider")
                        continue
                    valid.sort(key=lambda o: o.effective_at)
                    latest_obs = valid[-1]

                if latest_obs is None:
                    errors.append(f"{instrument.symbol}: Provider returned empty quote")
                    continue

                eff_dt = latest_obs.effective_at
                if timezone.is_naive(eff_dt):
                    eff_dt = timezone.make_aware(eff_dt, MARKET_TZ)

                series, _ = MarketDataSeries.objects.using('market_data').get_or_create(
                    instrument_id=instrument.id,
                    exchange=instrument.exchange or 'NSE',
                    source=latest_obs.source,
                    price_type=latest_obs.price_type,
                    currency=latest_obs.currency,
                    unit=latest_obs.unit,
                    pricing_methodology='EOD',
                    adjustment_methodology='RAW',
                    defaults={'description': f'Equity series for {instrument.symbol}'},
                )

                InstrumentCoverage.objects.using('market_data').update_or_create(
                    instrument_id=instrument.id,
                    defaults={
                        'price_type': latest_obs.price_type,
                        'cadence': CollectionCadence.EVERY_TRADING_DAY,
                        'freshness_hours': 24,
                        'grace_period_hours': 48,
                        'currency': latest_obs.currency,
                        'unit': latest_obs.unit,
                        'preferred_source': latest_obs.source,
                    },
                )

                existing = PriceObservation.objects.using('market_data').filter(
                    instrument_id=instrument.id,
                    series=series,
                    effective_at=eff_dt,
                    price_type=latest_obs.price_type,
                    source=latest_obs.source,
                    status=ObservationStatus.PUBLISHED,
                ).first()

                if existing:
                    skipped += 1
                    continue

                with transaction.atomic(using='market_data'):
                    obs = PriceObservation(
                        instrument_id=instrument.id,
                        series=series,
                        price_type=latest_obs.price_type,
                        value=latest_obs.value,
                        open_price=latest_obs.open_price,
                        high_price=latest_obs.high_price,
                        low_price=latest_obs.low_price,
                        volume=latest_obs.volume,
                        currency=latest_obs.currency,
                        unit=latest_obs.unit,
                        effective_at=eff_dt,
                        source=latest_obs.source,
                        source_reference=latest_obs.source_reference,
                        status=ObservationStatus.DRAFT,
                        trust_class=latest_obs.trust_class,
                        is_synthetic=False,
                        recorded_by_id=getattr(pub, 'id', None),
                    )
                    obs.save(using='market_data')
                    obs.status = ObservationStatus.PENDING_REVIEW
                    obs.save(using='market_data', update_fields=['status', 'updated_at'])
                    obs.publish(pub)
                    synced += 1

            except Exception as exc:
                logger.exception("Equity sync failed for %s: %s", instrument.symbol, exc)
                errors.append(f"{instrument.symbol}: {exc!s}")

        return {
            'synced': synced,
            'skipped': skipped,
            'processed': synced + skipped,
            'errors': errors,
        }
