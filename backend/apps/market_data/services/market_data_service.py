import json
import logging
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence

from django.core.exceptions import ValidationError
from django.db.models import Case, Count, F, IntegerField, Q, Value, When

from apps.market_data.models.instrument import AssetClass, Instrument
from apps.market_data.models.observation import ObservationStatus, PriceObservation, TrustClass
from apps.market_data.services.history_service import MarketHistoryService
from apps.market_data.services.movement_service import PriceMovementService
from apps.market_data.services.price_resolver import PriceResolver

logger = logging.getLogger(__name__)


@dataclass
class ResolvedQuote:
    id: Optional[str]
    instrument_id: str
    instrument: Instrument
    price: Optional[Decimal]
    open_price: Optional[Decimal]
    high_price: Optional[Decimal]
    low_price: Optional[Decimal]
    close_price: Optional[Decimal]
    volume: Optional[int]
    change_amount: Optional[Decimal]
    change_percent: Optional[Decimal]
    provider: str
    is_synthetic: bool
    interval: str
    timestamp: Optional[datetime]
    currency: str
    status: str
    notes: str = ''


class MarketDataService:
    """Compatibility facade over the authoritative PriceObservation resolver."""

    @classmethod
    def is_fresh(cls, point) -> bool:
        if not point or not point.timestamp:
            return False
        return point.timestamp <= datetime.now(timezone.utc)

    @classmethod
    def get_latest_quote(cls, instrument: Instrument, force_refresh: bool = False) -> ResolvedQuote:
        # Provider responses are not silently promoted to published observations.
        resolved = PriceResolver.resolve_price(instrument)
        if resolved.price is not None:
            movement = PriceMovementService.calculate_movement(
                instrument=instrument, current_price=resolved.price,
                current_dt=resolved.effective_at, price_type=resolved.price_type,
                currency=resolved.currency, unit=resolved.unit, series_id=resolved.series_id,
            )
            return ResolvedQuote(
                id=resolved.observation_id, instrument_id=str(instrument.id), instrument=instrument,
                price=resolved.price, open_price=None, high_price=None, low_price=None,
                close_price=resolved.price, volume=None,
                change_amount=movement.change_amount, change_percent=movement.change_percent,
                provider=resolved.source, is_synthetic=resolved.is_synthetic,
                interval='1D', timestamp=resolved.effective_at, currency=resolved.currency,
                status=resolved.status, notes=resolved.notes,
            )

        from apps.market_data.models.market_data_point import MarketDataPoint
        legacy = MarketDataPoint.objects.using('market_data').filter(instrument_id=instrument.id).order_by('-timestamp').first()
        if legacy and legacy.price is not None:
            return ResolvedQuote(
                id=str(legacy.id),
                instrument_id=str(instrument.id),
                instrument=instrument,
                price=legacy.price,
                open_price=legacy.open_price,
                high_price=legacy.high_price,
                low_price=legacy.low_price,
                close_price=legacy.close_price or legacy.price,
                volume=legacy.volume,
                change_amount=legacy.change_amount,
                change_percent=legacy.change_percent,
                provider=legacy.provider,
                is_synthetic=legacy.is_synthetic,
                interval=legacy.interval or '1D',
                timestamp=legacy.timestamp,
                currency=instrument.currency,
                status='AVAILABLE',
                notes='Legacy market data point.',
            )

        movement = PriceMovementService.calculate_movement(
            instrument=instrument, current_price=None,
            current_dt=None, price_type=None,
            currency=instrument.currency, unit='UNITS', series_id=None,
        )
        return ResolvedQuote(
            id=None, instrument_id=str(instrument.id), instrument=instrument,
            price=None, open_price=None, high_price=None, low_price=None,
            close_price=None, volume=None,
            change_amount=movement.change_amount, change_percent=movement.change_percent,
            provider='NONE', is_synthetic=False,
            interval='1D', timestamp=None, currency=instrument.currency,
            status=resolved.status, notes=resolved.notes,
        )

    @classmethod
    def persist_quote(cls, instrument: Instrument, quote_data):
        raise ValidationError(
            'Direct MarketDataPoint quote persistence is deprecated. '
            'Create a PriceObservation through the review and publication workflow.'
        )

    @classmethod
    def get_latest_quotes_bulk(cls, instruments: Sequence[Instrument]) -> Dict[Any, ResolvedQuote]:
        """Resolve latest quotes and daily movements across instruments in bounded batch queries."""
        unique = list({inst.id: inst for inst in instruments}.values())
        if not unique:
            return {}

        resolved_map = PriceResolver.resolve_prices_bulk(unique)
        movement_map = PriceMovementService.calculate_movements_bulk(resolved_map)

        missing_ids = [
            inst.id
            for inst in unique
            if not (resolved_map.get(inst.id) and resolved_map[inst.id].price is not None)
        ]
        legacy_by_inst: Dict[Any, Any] = {}
        if missing_ids:
            from apps.market_data.models.market_data_point import MarketDataPoint
            for row in (
                MarketDataPoint.objects.using('market_data')
                .filter(instrument_id__in=missing_ids)
                .order_by('instrument_id', '-timestamp')
            ):
                legacy_by_inst.setdefault(row.instrument_id, row)

        quotes: Dict[Any, ResolvedQuote] = {}
        for inst in unique:
            resolved = resolved_map.get(inst.id)
            if resolved and resolved.price is not None:
                movement = movement_map.get(inst.id)
                quotes[inst.id] = ResolvedQuote(
                    id=resolved.observation_id,
                    instrument_id=str(inst.id),
                    instrument=inst,
                    price=resolved.price,
                    open_price=None,
                    high_price=None,
                    low_price=None,
                    close_price=resolved.price,
                    volume=None,
                    change_amount=movement.change_amount if movement else None,
                    change_percent=movement.change_percent if movement else None,
                    provider=resolved.source,
                    is_synthetic=resolved.is_synthetic,
                    interval='1D',
                    timestamp=resolved.effective_at,
                    currency=resolved.currency,
                    status=resolved.status,
                    notes=resolved.notes,
                )
                continue

            legacy = legacy_by_inst.get(inst.id)
            if legacy and legacy.price is not None:
                quotes[inst.id] = ResolvedQuote(
                    id=str(legacy.id),
                    instrument_id=str(inst.id),
                    instrument=inst,
                    price=legacy.price,
                    open_price=legacy.open_price,
                    high_price=legacy.high_price,
                    low_price=legacy.low_price,
                    close_price=legacy.close_price or legacy.price,
                    volume=legacy.volume,
                    change_amount=legacy.change_amount,
                    change_percent=legacy.change_percent,
                    provider=legacy.provider,
                    is_synthetic=legacy.is_synthetic,
                    interval=legacy.interval or '1D',
                    timestamp=legacy.timestamp,
                    currency=inst.currency,
                    status='AVAILABLE',
                    notes='Legacy market data point.',
                )
                continue

            quotes[inst.id] = ResolvedQuote(
                id=None,
                instrument_id=str(inst.id),
                instrument=inst,
                price=None,
                open_price=None,
                high_price=None,
                low_price=None,
                close_price=None,
                volume=None,
                change_amount=None,
                change_percent=None,
                provider='NONE',
                is_synthetic=False,
                interval='1D',
                timestamp=None,
                currency=inst.currency,
                status=resolved.status if resolved else 'UNAVAILABLE',
                notes=resolved.notes if resolved else '',
            )
        return quotes

    @classmethod
    def get_history(cls, instrument: Instrument, start_date: date, end_date: date, interval: str = '1D') -> List[Any]:
        result = MarketHistoryService.get_history(
            instrument=instrument, start_date=start_date, end_date=end_date, interval=interval
        )
        return result.points

    DIRECTORY_ASSET_CLASSES = (
        AssetClass.EQUITY,
        AssetClass.MUTUAL_FUND,
        AssetClass.CRYPTO,
        AssetClass.INDEX,
    )
    TRUSTED_CLASSES = (
        TrustClass.VERIFIED_OFFICIAL,
        TrustClass.VERIFIED_PERMITTED_SECONDARY,
        TrustClass.MANUAL_VERIFIED,
        TrustClass.CORRECTED,
    )

    @classmethod
    def get_active_counts(cls) -> Dict[str, int]:
        """Return active instrument counts across all four market directory tabs."""
        counts = {ac: 0 for ac in cls.DIRECTORY_ASSET_CLASSES}
        rows = (
            Instrument.objects.using('default')
            .filter(is_active=True, asset_class__in=cls.DIRECTORY_ASSET_CLASSES)
            .values('asset_class')
            .annotate(total=Count('id'))
        )
        for row in rows:
            counts[row['asset_class']] = row['total']
        return counts

    @classmethod
    def _fetch_latest_and_monthly_metrics(
        cls, resolved_map: Dict[Any, Any]
    ) -> tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        """Fetch latest OHLCV fields and 30-day rolling volume/return per resolved instrument."""
        obs_ids = []
        inst_current: Dict[str, Any] = {}
        for inst_id, resolved in resolved_map.items():
            if not resolved or resolved.price is None:
                continue
            if resolved.observation_id:
                obs_ids.append(resolved.observation_id)
            if resolved.effective_at:
                inst_current[str(inst_id)] = resolved

        obs_details: Dict[str, Dict[str, Any]] = {}
        if obs_ids:
            for row in (
                PriceObservation.objects.using('market_data')
                .filter(id__in=obs_ids)
                .values('id', 'high_price', 'low_price', 'volume', 'notes')
            ):
                obs_details[str(row['id'])] = row

        window_metrics: Dict[str, Dict[str, Any]] = {}
        if inst_current:
            cutoff_35d = min(r.effective_at for r in inst_current.values()) - timedelta(days=35)
            rows = (
                PriceObservation.objects.using('market_data')
                .filter(
                    instrument_id__in=list(inst_current.keys()),
                    status=ObservationStatus.PUBLISHED,
                    is_synthetic=False,
                    trust_class__in=cls.TRUSTED_CLASSES,
                    effective_at__gte=cutoff_35d,
                )
                .exclude(corrections__status=ObservationStatus.PUBLISHED)
                .order_by('instrument_id', 'effective_at', '-published_at')
                .values_list(
                    'instrument_id',
                    'series_id',
                    'price_type',
                    'currency',
                    'unit',
                    'effective_at',
                    'value',
                    'volume',
                )
            )
            grouped: Dict[str, List[tuple[datetime, Decimal, Optional[int], str]]] = {}
            for iid, sid, p_type, curr, unit, eff_at, val, vol in rows:
                iid_str = str(iid)
                resolved = inst_current.get(iid_str)
                if not resolved:
                    continue
                if p_type != resolved.price_type or curr != resolved.currency or unit != resolved.unit:
                    continue
                grouped.setdefault(iid_str, []).append((eff_at, val, vol, str(sid)))

            for iid_str, resolved in inst_current.items():
                curr_dt = resolved.effective_at
                curr_price = resolved.price
                pts = [
                    p for p in grouped.get(iid_str, [])
                    if p[0] <= curr_dt and (curr_dt - p[0]) <= timedelta(days=35)
                ]
                # Deduplicate same market day across series, preferring current series
                by_day: Dict[Any, tuple[datetime, Decimal, Optional[int], str]] = {}
                for eff_at, val, vol, sid in pts:
                    m_day = eff_at.date()
                    prev_entry = by_day.get(m_day)
                    if prev_entry is None or (
                        sid == str(resolved.series_id) and prev_entry[3] != str(resolved.series_id)
                    ):
                        by_day[m_day] = (eff_at, val, vol, sid)
                    elif prev_entry is not None and (prev_entry[2] is None or prev_entry[2] == 0) and vol:
                        by_day[m_day] = (prev_entry[0], prev_entry[1], vol, prev_entry[3])

                daily_pts = sorted(by_day.values(), key=lambda x: x[0])

                vol_sum = 0
                has_vol = False
                for _, _, vol, _ in daily_pts:
                    if vol is not None and vol > 0:
                        vol_sum += int(vol)
                        has_vol = True

                change_30d_pct = None
                if daily_pts and daily_pts[0][1] and daily_pts[0][1] > Decimal('0'):
                    base_dt, base_val, _, _ = daily_pts[0]
                    if (curr_dt - base_dt) >= timedelta(days=5):
                        pct = ((curr_price - base_val) / base_val) * Decimal('100')
                        change_30d_pct = str(pct.quantize(Decimal('0.01')))

                window_metrics[iid_str] = {
                    'monthly_volume': vol_sum if has_vol else None,
                    'change_30d_percent': change_30d_pct,
                }

        return obs_details, window_metrics

    @classmethod
    def _format_market_items(cls, instruments: Sequence[Instrument]) -> List[Dict[str, Any]]:
        """Resolve latest prices, daily movement, and 30d metrics in bulk for a bounded list."""
        resolved_map = PriceResolver.resolve_prices_bulk(instruments)
        movement_map = PriceMovementService.calculate_movements_bulk(resolved_map)
        obs_details, window_metrics = cls._fetch_latest_and_monthly_metrics(resolved_map)

        formatted: List[Dict[str, Any]] = []
        for inst in instruments:
            try:
                resolved = resolved_map.get(inst.id)
                movement = movement_map.get(inst.id)
                available = bool(resolved and resolved.price is not None)

                obs_row = obs_details.get(resolved.observation_id) if (resolved and resolved.observation_id) else None
                extra_meta: Dict[str, Any] = {}
                raw_notes = (obs_row.get('notes') if obs_row else None) or (resolved.notes if resolved else None)
                if raw_notes:
                    try:
                        if isinstance(raw_notes, str) and raw_notes.strip().startswith('{'):
                            extra_meta = json.loads(raw_notes)
                    except Exception:
                        pass

                win_row = window_metrics.get(str(inst.id)) if available else None
                ref = getattr(inst, 'reference_data', None)
                ref_mcap = getattr(ref, 'market_cap', None) if ref else None
                comp_meta = (
                    ref.details.get('composition', {})
                    if (ref and isinstance(ref.details, dict) and isinstance(ref.details.get('composition'), dict))
                    else {}
                )

                raw_vol = obs_row.get('volume') if obs_row else None
                if raw_vol is None and extra_meta.get('volume_24h'):
                    try:
                        raw_vol = int(Decimal(str(extra_meta['volume_24h'])))
                    except Exception:
                        raw_vol = None

                formatted.append({
                    'id': str(inst.id),
                    'symbol': inst.symbol,
                    'name': inst.name,
                    'asset_class': inst.asset_class,
                    'exchange': inst.exchange,
                    'price': str(resolved.price) if available else None,
                    'high_price': str(obs_row['high_price']) if (obs_row and obs_row.get('high_price') is not None) else None,
                    'low_price': str(obs_row['low_price']) if (obs_row and obs_row.get('low_price') is not None) else None,
                    'volume': raw_vol,
                    'monthly_volume': win_row['monthly_volume'] if win_row else None,
                    'change_amount': str(movement.change_amount) if movement and movement.change_amount is not None else None,
                    'change_percent': str(movement.change_percent) if movement and movement.change_percent is not None else None,
                    'change_30d_percent': win_row['change_30d_percent'] if win_row else None,
                    'is_synthetic': bool(resolved and resolved.is_synthetic),
                    'timestamp': resolved.effective_at.isoformat() if resolved and resolved.effective_at else None,
                    'status': resolved.status if resolved else 'UNAVAILABLE',
                    'source': resolved.source if resolved else None,
                    'series_id': resolved.series_id if resolved else None,
                    'observation_id': resolved.observation_id if resolved else None,
                    'data_version': resolved.data_version if resolved else None,
                    'currency': resolved.currency if resolved else inst.currency,
                    'unit': resolved.unit if resolved else None,
                    'market_cap': str(ref_mcap) if ref_mcap is not None else extra_meta.get('market_cap'),
                    'volume_24h': extra_meta.get('volume_24h'),
                    'fund_house': extra_meta.get('fund_house') or comp_meta.get('fund_house'),
                    'scheme_code': getattr(inst, 'scheme_code', None),
                    'isin': getattr(inst, 'isin', None),
                    'plan_type': extra_meta.get('plan_type'),
                    'option_type': extra_meta.get('option_type'),
                    'sector': getattr(ref, 'sector', None) if ref else None,
                    'market_cap_category': getattr(ref, 'market_cap_category', None) if ref else None,
                })
            except Exception as exc:
                logger.warning('Market overview resolution failed for %s: %s', inst.symbol, exc)
                formatted.append({
                    'id': str(inst.id),
                    'symbol': inst.symbol,
                    'name': inst.name,
                    'asset_class': inst.asset_class,
                    'exchange': inst.exchange,
                    'price': None,
                    'change_amount': None,
                    'change_percent': None,
                    'is_synthetic': False,
                    'timestamp': None,
                    'status': 'UNAVAILABLE',
                })
        return formatted

    @classmethod
    def get_top_movers(cls, limit: int = 12) -> Dict[str, List[Dict[str, Any]]]:
        """Compute top gainers and losers across 1D, 1W, and 1M horizons in a single query."""
        instruments = {
            inst.id: inst
            for inst in Instrument.objects.using('default')
            .filter(is_active=True, asset_class__in=[AssetClass.EQUITY, AssetClass.CRYPTO, AssetClass.MUTUAL_FUND])
            .only('id', 'symbol', 'name', 'asset_class', 'exchange', 'currency')
        }
        if not instruments:
            return {'1D': [], '1W': [], '1M': []}

        cutoff_35d = datetime.now(timezone.utc) - timedelta(days=35)
        rows = (
            PriceObservation.objects.using('market_data')
            .filter(
                status=ObservationStatus.PUBLISHED,
                is_synthetic=False,
                trust_class__in=cls.TRUSTED_CLASSES,
                effective_at__gte=cutoff_35d,
                value__gt=Decimal('0'),
            )
            .exclude(corrections__status=ObservationStatus.PUBLISHED)
            .order_by('effective_at', 'published_at')
            .values_list('instrument_id', 'series_id', 'effective_at', 'value')
        )

        # Keep observations grouped per (instrument_id, series_id) without mixing distinct series
        series_map: Dict[Any, Dict[Any, List[tuple[datetime, Decimal]]]] = {}
        for inst_id, sid, eff_at, val in rows:
            if inst_id not in instruments or not sid:
                continue
            series_map.setdefault(inst_id, {}).setdefault(sid, []).append((eff_at, val))

        buckets: Dict[str, List[Dict[str, Any]]] = {'1D': [], '1W': [], '1M': []}
        for inst_id, per_series in series_map.items():
            # Select series with the most recent observation
            pts = max(per_series.values(), key=lambda arr: arr[-1][0])
            if len(pts) < 2:
                continue
            inst = instruments[inst_id]
            latest_dt, latest_val = pts[-1]

            # 1D: latest vs immediate previous observation
            prev_val = pts[-2][1]
            # 1W: baseline at ~7 days prior (between 4d and 11d ago, closest to 7d)
            target_1w = latest_dt - timedelta(days=7)
            week_candidates = [p for p in pts[:-1] if timedelta(days=3) <= (latest_dt - p[0]) <= timedelta(days=12)]
            week_base = min(week_candidates, key=lambda p: abs((p[0] - target_1w).total_seconds()))[1] if week_candidates else None
            # 1M: baseline >= 15 days prior (earliest in window)
            month_candidates = [p for p in pts[:-1] if (latest_dt - p[0]) >= timedelta(days=15)]
            month_base = month_candidates[0][1] if month_candidates else None

            for horizon, base_val in (('1D', prev_val), ('1W', week_base), ('1M', month_base)):
                if not base_val or base_val <= Decimal('0'):
                    continue
                change_amt = latest_val - base_val
                pct = ((change_amt / base_val) * Decimal('100')).quantize(Decimal('0.01'))
                if abs(pct) > Decimal('500'):
                    continue
                buckets[horizon].append({
                    'id': str(inst.id),
                    'symbol': inst.symbol,
                    'name': inst.name,
                    'asset_class': inst.asset_class,
                    'exchange': inst.exchange,
                    'price': str(latest_val),
                    'change_amount': str(change_amt.quantize(Decimal('0.0001'))),
                    'change_percent': str(pct),
                    'currency': inst.currency,
                    'timestamp': latest_dt.isoformat(),
                })

        for horizon in ('1D', '1W', '1M'):
            buckets[horizon].sort(key=lambda x: abs(Decimal(x['change_percent'])), reverse=True)
            buckets[horizon] = buckets[horizon][:limit]

        return buckets

    VALID_DIRECTORY_SORTS = ('market_cap_desc', 'market_cap_asc', 'symbol_asc')
    VALID_MARKET_CAP_CATEGORIES = ('LARGE_CAP', 'MID_CAP', 'SMALL_CAP', 'MICRO_CAP')

    @classmethod
    def _apply_directory_ordering(cls, qs, asset_class: str, sort: str):
        if sort == 'symbol_asc':
            return qs.order_by('symbol', 'id')

        if sort == 'market_cap_asc':
            tier_asc = Case(
                When(reference_data__market_cap_category='MICRO_CAP', then=Value(1)),
                When(reference_data__market_cap_category='SMALL_CAP', then=Value(2)),
                When(reference_data__market_cap_category='MID_CAP', then=Value(3)),
                When(reference_data__market_cap_category='LARGE_CAP', then=Value(4)),
                default=Value(5),
                output_field=IntegerField(),
            )
            return qs.order_by(F('reference_data__market_cap').asc(nulls_last=True), tier_asc, 'symbol', 'id')

        tier_desc = Case(
            When(reference_data__market_cap_category='LARGE_CAP', then=Value(1)),
            When(reference_data__market_cap_category='MID_CAP', then=Value(2)),
            When(reference_data__market_cap_category='SMALL_CAP', then=Value(3)),
            When(reference_data__market_cap_category='MICRO_CAP', then=Value(4)),
            default=Value(5),
            output_field=IntegerField(),
        )
        if asset_class == AssetClass.CRYPTO:
            btc_first = Case(
                When(symbol='BTC', then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
            return qs.order_by(
                F('reference_data__market_cap').desc(nulls_last=True),
                btc_first,
                tier_desc,
                'symbol',
                'id',
            )
        return qs.order_by(F('reference_data__market_cap').desc(nulls_last=True), tier_desc, 'symbol', 'id')

    @classmethod
    def get_market_directory(
        cls,
        asset_class: str = 'EQUITY',
        page: int = 1,
        page_size: int = 25,
        search: str = '',
        sort: Optional[str] = None,
        market_cap_category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return paginated, batch-resolved market directory items for an asset class."""
        ac_upper = (asset_class or 'EQUITY').upper().strip()
        if ac_upper not in cls.DIRECTORY_ASSET_CLASSES:
            raise ValidationError(f'Unsupported asset_class: {asset_class}')

        default_sort = 'market_cap_desc' if ac_upper in (AssetClass.CRYPTO, AssetClass.EQUITY) else 'symbol_asc'
        resolved_sort = (sort or default_sort).strip().lower()
        if resolved_sort not in cls.VALID_DIRECTORY_SORTS:
            raise ValidationError(f'Unsupported sort option: {sort}')

        cap_filter: Optional[str] = None
        if market_cap_category and str(market_cap_category).strip().upper() not in ('', 'ALL'):
            cap_upper = str(market_cap_category).strip().upper()
            if cap_upper not in cls.VALID_MARKET_CAP_CATEGORIES:
                raise ValidationError(f'Unsupported market_cap_category: {market_cap_category}')
            cap_filter = cap_upper

        safe_page = max(1, int(page))
        safe_page_size = max(1, min(int(page_size), 50))

        qs = (
            Instrument.objects.using('default')
            .select_related('reference_data')
            .filter(is_active=True, asset_class=ac_upper)
        )
        if cap_filter:
            qs = qs.filter(reference_data__market_cap_category=cap_filter)

        cleaned_search = (search or '').strip()
        if cleaned_search:
            qs = qs.filter(
                Q(symbol__icontains=cleaned_search)
                | Q(name__icontains=cleaned_search)
                | Q(isin__icontains=cleaned_search)
                | Q(scheme_code__icontains=cleaned_search)
                | Q(exchange__icontains=cleaned_search)
                | Q(reference_data__sector__icontains=cleaned_search)
                | Q(reference_data__industry__icontains=cleaned_search)
            )
        qs = cls._apply_directory_ordering(qs, ac_upper, resolved_sort)

        total = qs.count()
        total_pages = max(1, math.ceil(total / safe_page_size)) if total > 0 else 1
        if safe_page > total_pages:
            safe_page = total_pages
        offset = (safe_page - 1) * safe_page_size

        page_instruments = list(qs[offset:offset + safe_page_size])
        results = cls._format_market_items(page_instruments)

        return {
            'asset_class': ac_upper,
            'page': safe_page,
            'page_size': safe_page_size,
            'total': total,
            'total_pages': total_pages,
            'has_next': safe_page < total_pages,
            'has_previous': safe_page > 1,
            'sort': resolved_sort,
            'market_cap_category': cap_filter,
            'counts': cls.get_active_counts(),
            'results': results,
        }

    @classmethod
    def get_market_overview(cls) -> Dict[str, Any]:
        indices = list(
            Instrument.objects.select_related('reference_data')
            .filter(asset_class='INDEX', is_active=True)
            .order_by('symbol')[:5]
        )
        equities = list(
            cls._apply_directory_ordering(
                Instrument.objects.select_related('reference_data').filter(asset_class='EQUITY', is_active=True),
                AssetClass.EQUITY,
                'market_cap_desc',
            )[:8]
        )
        mutual_funds = list(
            Instrument.objects.select_related('reference_data')
            .filter(asset_class='MUTUAL_FUND', is_active=True)
            .order_by('symbol')[:8]
        )
        cryptos = list(
            cls._apply_directory_ordering(
                Instrument.objects.select_related('reference_data').filter(asset_class='CRYPTO', is_active=True),
                AssetClass.CRYPTO,
                'market_cap_desc',
            )[:10]
        )
        all_instruments = indices + equities + mutual_funds + cryptos
        formatted_by_id = {
            item['id']: item for item in cls._format_market_items(all_instruments)
        }

        return {
            'indices': [formatted_by_id[str(i.id)] for i in indices if str(i.id) in formatted_by_id],
            'equities': [formatted_by_id[str(i.id)] for i in equities if str(i.id) in formatted_by_id],
            'mutual_funds': [formatted_by_id[str(i.id)] for i in mutual_funds if str(i.id) in formatted_by_id],
            'cryptocurrencies': [formatted_by_id[str(i.id)] for i in cryptos if str(i.id) in formatted_by_id],
            'movers': cls.get_top_movers(),
            'counts': cls.get_active_counts(),
            'is_demo_mode': False,
            'demo_notice': '',
        }
