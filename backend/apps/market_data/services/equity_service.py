"""Equity and ETF market data synchronization service."""
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, time, timedelta
from datetime import timezone as dt_timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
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
        lookback_days: int = 7,
    ) -> Dict[str, Any]:
        """Fetch latest equity prices idempotently and publish valid observations."""
        if not getattr(settings, 'EQUITY_FEED_ENABLED', True):
            return {
                'synced': 0,
                'skipped': 0,
                'errors': ['Equity market data feed is disabled in settings.'],
            }

        if symbols:
            normalized = [str(s).upper().strip() for s in symbols if str(s).strip()]
            instruments = list(
                Instrument.objects.using('default')
                .filter(
                    asset_class__in=[AssetClass.EQUITY, AssetClass.INDEX],
                    is_active=True,
                    symbol__in=normalized,
                )
                .order_by('symbol')
            )
        else:
            from apps.assets.models.investment import Investment
            held_ids = set(
                Investment.objects.using('default')
                .filter(is_active=True, instrument_id__isnull=False)
                .values_list('instrument_id', flat=True)
                .distinct()
            )
            all_active = list(
                Instrument.objects.using('default')
                .filter(
                    asset_class__in=[AssetClass.EQUITY, AssetClass.INDEX],
                    is_active=True,
                )
                .order_by('symbol')
            )
            # Prioritize user-held securities and indices first, then all remaining equities
            priority = [i for i in all_active if i.id in held_ids or i.asset_class == AssetClass.INDEX]
            remaining = [i for i in all_active if i.id not in held_ids and i.asset_class != AssetClass.INDEX]
            instruments = priority + remaining

        if not instruments:
            return {'synced': 0, 'skipped': 0, 'errors': []}

        pub = publisher or SystemPublisher()
        pub_active = getattr(pub, 'is_active', True)
        pub_authorized = bool(
            pub_active and (
                getattr(pub, 'is_system', False)
                or getattr(pub, 'is_superuser', False)
                or getattr(pub, 'is_staff', False)
                or (hasattr(pub, 'groups') and pub.groups.filter(name='MarketDataPublisher').exists())
            )
        )
        if not pub_authorized:
            raise ValidationError('An active MarketDataPublisher, staff user or superuser is required.')

        eq_adapter = adapter or EquityIndexAdapter()
        today = timezone.now().astimezone(MARKET_TZ).date()
        lookback_start = today - timedelta(days=max(1, lookback_days))
        lookback_dt = datetime.combine(lookback_start - timedelta(days=1), time.min, tzinfo=MARKET_TZ).astimezone(dt_timezone.utc)

        inst_ids = [inst.id for inst in instruments]
        series_by_key: Dict[tuple, List[MarketDataSeries]] = {}
        for s in (
            MarketDataSeries.objects.using('market_data')
            .filter(instrument_id__in=inst_ids, adjustment_methodology='RAW', is_active=True)
            .order_by('created_at', 'id')
        ):
            s_key = (str(s.instrument_id), s.exchange, s.source, s.price_type, s.currency, s.unit)
            series_by_key.setdefault(s_key, []).append(s)

        coverage_by_inst = {
            str(c.instrument_id): c
            for c in InstrumentCoverage.objects.using('market_data').filter(instrument_id__in=inst_ids)
        }

        existing_dates_by_series: Dict[str, set] = {}
        for sid, eff_at in (
            PriceObservation.objects.using('market_data')
            .filter(
                instrument_id__in=inst_ids,
                status=ObservationStatus.PUBLISHED,
                effective_at__gte=lookback_dt,
            )
            .values_list('series_id', 'effective_at')
        ):
            existing_dates_by_series.setdefault(str(sid), set()).add(eff_at.astimezone(MARKET_TZ).date())

        mode = getattr(settings, 'MARKET_DATA_PROVIDER_MODE', 'PRODUCTION').upper()
        truedata = provider_registry.get('TRUEDATA')
        use_truedata = (
            mode == 'PRODUCTION'
            and truedata is not None
            and getattr(truedata, 'is_implemented', False)
        )

        # Prefetch Yahoo chart history concurrently for large batches while keeping DB writes sequential
        prefetched_obs: Dict[Any, List[NormalizedObservation]] = {}
        if not use_truedata and adapter is None and len(instruments) > 20:
            supported_batch = [inst for inst in instruments if eq_adapter.supports(inst)]
            with ThreadPoolExecutor(max_workers=8) as pool:
                future_map = {
                    pool.submit(eq_adapter.fetch_history, inst, lookback_start, today): inst.id
                    for inst in supported_batch
                }
                for fut in as_completed(future_map):
                    inst_id = future_map[fut]
                    try:
                        prefetched_obs[inst_id] = fut.result()
                    except Exception:
                        prefetched_obs[inst_id] = []

        synced = 0
        skipped = 0
        errors: List[str] = []

        for instrument in instruments:
            try:
                obs_batch: List[NormalizedObservation] = []

                if use_truedata:
                    quote = truedata.get_quote(instrument)
                    if quote and quote.price is not None and quote.price > 0:
                        obs_batch = [NormalizedObservation(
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
                        )]
                else:
                    if not eq_adapter.supports(instrument):
                        skipped += 1
                        continue
                    observations = (
                        prefetched_obs[instrument.id]
                        if instrument.id in prefetched_obs
                        else eq_adapter.fetch_history(instrument, lookback_start, today)
                    )
                    valid = [
                        obs for obs in observations
                        if obs.value is not None and obs.value > 0
                    ]
                    if not valid:
                        logger.warning("Equity sync: no valid observations returned for %s", instrument.symbol)
                        errors.append(f"{instrument.symbol}: No data returned by provider")
                        continue
                    valid.sort(key=lambda o: o.effective_at)
                    obs_batch = valid

                if not obs_batch:
                    errors.append(f"{instrument.symbol}: Provider returned empty quote")
                    continue

                first_obs = obs_batch[-1]
                s_key = (
                    str(instrument.id),
                    instrument.exchange or 'NSE',
                    first_obs.source,
                    first_obs.price_type,
                    first_obs.currency,
                    first_obs.unit,
                )
                existing_series = series_by_key.get(s_key, [])
                if existing_series:
                    series = next(
                        (s for s in existing_series if s.pricing_methodology == 'EOD'),
                        existing_series[0],
                    )
                else:
                    series, _ = MarketDataSeries.objects.using('market_data').get_or_create(
                        instrument_id=instrument.id,
                        exchange=instrument.exchange or 'NSE',
                        source=first_obs.source,
                        price_type=first_obs.price_type,
                        currency=first_obs.currency,
                        unit=first_obs.unit,
                        pricing_methodology='EOD',
                        adjustment_methodology='RAW',
                        defaults={'description': f'Equity series for {instrument.symbol}'},
                    )
                    series_by_key.setdefault(s_key, []).append(series)

                existing_cov = coverage_by_inst.get(str(instrument.id))
                if (
                    existing_cov is None
                    or existing_cov.preferred_source != first_obs.source
                    or existing_cov.cadence != CollectionCadence.EVERY_TRADING_DAY
                    or existing_cov.price_type != first_obs.price_type
                    or existing_cov.currency != first_obs.currency
                    or existing_cov.unit != first_obs.unit
                ):
                    InstrumentCoverage.objects.using('market_data').update_or_create(
                        instrument_id=instrument.id,
                        defaults={
                            'price_type': first_obs.price_type,
                            'cadence': CollectionCadence.EVERY_TRADING_DAY,
                            'freshness_hours': 24,
                            'grace_period_hours': 48,
                            'currency': first_obs.currency,
                            'unit': first_obs.unit,
                            'preferred_source': first_obs.source,
                        },
                    )

                series_dates = existing_dates_by_series.setdefault(str(series.id), set())
                pending_to_save = []
                for cand_obs in obs_batch:
                    eff_dt = cand_obs.effective_at
                    if timezone.is_naive(eff_dt):
                        eff_dt = timezone.make_aware(eff_dt, MARKET_TZ)
                    m_date = eff_dt.astimezone(MARKET_TZ).date()
                    if m_date in series_dates:
                        skipped += 1
                        continue
                    series_dates.add(m_date)
                    pending_to_save.append((cand_obs, eff_dt))

                if pending_to_save:
                    now_ts = timezone.now()
                    pub_id = getattr(pub, 'id', None)
                    with transaction.atomic(using='market_data'):
                        for cand_obs, eff_dt in pending_to_save:
                            obs = PriceObservation(
                                instrument_id=instrument.id,
                                series=series,
                                price_type=cand_obs.price_type,
                                value=cand_obs.value,
                                open_price=cand_obs.open_price,
                                high_price=cand_obs.high_price,
                                low_price=cand_obs.low_price,
                                volume=cand_obs.volume,
                                currency=cand_obs.currency,
                                unit=cand_obs.unit,
                                effective_at=eff_dt,
                                source=cand_obs.source,
                                source_reference=cand_obs.source_reference,
                                status=ObservationStatus.PUBLISHED,
                                trust_class=cand_obs.trust_class,
                                is_synthetic=False,
                                recorded_by_id=pub_id,
                                published_by_id=pub_id,
                                published_at=now_ts,
                            )
                            obs.save(using='market_data')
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
