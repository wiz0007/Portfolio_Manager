"""Indian mutual fund market data synchronization and ingestion service."""
import json
import logging
import re
import urllib.parse
import urllib.request
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.conf import settings
from django.db.models import Q

from apps.market_data.models.coverage import (
    CollectionCadence,
    CoverageStatus,
    InstrumentCoverage,
    PriceType,
    QuotationUnit,
)
from apps.market_data.models.instrument import AssetClass, Instrument, InstrumentStatus
from apps.market_data.models.observation import ObservationStatus, PriceObservation, TrustClass
from apps.market_data.models.provider_mapping import ProviderInstrumentMapping
from apps.market_data.models.series import MarketDataSeries
from apps.market_data.models.sync_event import InstrumentSyncEvent
from apps.market_data.providers.mfapi.client import MFAPIClient
from apps.market_data.providers.mfapi.constants import CURATED_SCHEMES
from apps.market_data.providers.mfapi.exceptions import MFAPIError, MFAPINotFoundError
from apps.market_data.providers.mfapi.serializers import (
    classify_scheme,
    serialize_nav_data,
    serialize_scheme_meta,
)
from apps.market_data.services.sync_service import InstrumentIdentitySyncService
from apps.market_data.services.system_publisher import SystemPublisher

logger = logging.getLogger(__name__)


class MutualFundMarketDataService:
    """Ingests mutual fund catalogue, latest NAVs, and historical series from MFAPI / AMFI."""

    @classmethod
    def fetch_provider_catalogue(cls, client: Optional[MFAPIClient] = None) -> List[Dict[str, Any]]:
        """Retrieves full scheme catalogue directly from MFAPI /mf endpoint."""
        mf_client = client or MFAPIClient()
        return mf_client.get_all_schemes()

    @classmethod
    def sync_catalogue(
        cls,
        schemes: Optional[List[Dict[str, Any]]] = None,
        client: Optional[MFAPIClient] = None,
    ) -> Dict[str, Any]:
        """
        Creates canonical Instrument entries, secondary mappings, coverage, and series
        for Indian mutual fund schemes using stable scheme_code identity.
        """
        if not getattr(settings, 'MFAPI_ENABLED', True):
            return {'total_synced': 0, 'created': 0, 'updated': 0, 'schemes': [], 'status': 'DISABLED'}

        schemes_to_sync = schemes or CURATED_SCHEMES
        created_count = 0
        updated_count = 0
        synced_schemes = []

        for item in schemes_to_sync:
            scheme_code = str(item.get('scheme_code') or item.get('schemeCode', '')).strip()
            scheme_name = str(item.get('scheme_name') or item.get('schemeName', '')).strip()
            fund_house = str(item.get('fund_house', '')).strip()
            isin = item.get('isin')

            if not scheme_code or not scheme_name:
                continue

            classification = classify_scheme(scheme_name)
            plan_type = item.get('plan_type') or classification['plan_type']
            option_type = item.get('option_type') or classification['option_type']

            # 1. Resolve canonical Instrument by scheme_code & asset_class
            instrument = Instrument.objects.using('default').filter(
                scheme_code=scheme_code,
                asset_class=AssetClass.MUTUAL_FUND,
            ).first()

            if instrument is None:
                # Also check mapping in market_data database
                mapping = ProviderInstrumentMapping.objects.using('market_data').filter(
                    provider_name='MFAPI',
                    provider_symbol=scheme_code,
                ).first()
                if mapping:
                    instrument = Instrument.objects.using('default').filter(id=mapping.instrument_id).first()

            if instrument is None:
                instrument = Instrument(
                    symbol=scheme_code,
                    name=scheme_name,
                    asset_class=AssetClass.MUTUAL_FUND,
                    exchange='AMFI',
                    currency='INR',
                    scheme_code=scheme_code,
                    isin=isin,
                    status=InstrumentStatus.ACTIVE,
                    is_active=True,
                )
                instrument.save(using='default')
                created_count += 1
            else:
                updated = False
                if instrument.name != scheme_name:
                    instrument.name = scheme_name
                    updated = True
                if isin and instrument.isin != isin:
                    instrument.isin = isin
                    updated = True
                if not instrument.is_active:
                    instrument.is_active = True
                    updated = True
                if updated:
                    instrument.save(using='default')
                    updated_count += 1

            # 2. Synchronize to MarketInstrumentReference via outbox
            event = InstrumentSyncEvent.objects.using('default').filter(
                instrument_id=instrument.id,
                identity_version=instrument.identity_version or 1,
            ).first()
            if event:
                InstrumentIdentitySyncService.apply_sync_event(event)

            metadata = {
                'scheme_code': scheme_code,
                'scheme_name': scheme_name,
                'fund_house': fund_house,
                'plan_type': plan_type,
                'option_type': option_type,
                'isin': isin,
            }

            # 3. Provider mappings in market_data database (MFAPI primary, AMFI secondary)
            ProviderInstrumentMapping.objects.using('market_data').update_or_create(
                provider_name='MFAPI',
                provider_symbol=scheme_code,
                defaults={
                    'instrument_id': instrument.id,
                    'is_primary': True,
                    'metadata': metadata,
                },
            )
            ProviderInstrumentMapping.objects.using('market_data').update_or_create(
                provider_name='AMFI',
                provider_symbol=scheme_code,
                defaults={
                    'instrument_id': instrument.id,
                    'is_primary': False,
                    'metadata': metadata,
                },
            )

            # 4. Coverage policy: daily business-day collection cadence, 24h freshness, 48h grace
            InstrumentCoverage.objects.using('market_data').update_or_create(
                instrument_id=instrument.id,
                defaults={
                    'price_type': PriceType.NAV,
                    'cadence': CollectionCadence.EVERY_BUSINESS_DAY,
                    'status': CoverageStatus.ACTIVE,
                    'currency': 'INR',
                    'unit': QuotationUnit.UNITS,
                    'preferred_source': 'MFAPI',
                    'freshness_hours': 24,
                    'grace_period_hours': 48,
                },
            )

            # 5. MarketDataSeries in market_data database
            series, _ = MarketDataSeries.objects.using('market_data').get_or_create(
                instrument_id=instrument.id,
                exchange='AMFI',
                source='MFAPI',
                price_type=PriceType.NAV,
                currency='INR',
                unit=QuotationUnit.UNITS,
                pricing_methodology='OFFICIAL_NAV',
                adjustment_methodology='RAW',
                defaults={'description': f'Official NAV series for {scheme_name} (INR)'},
            )

            synced_schemes.append({
                'id': str(instrument.id),
                'scheme_code': scheme_code,
                'scheme_name': scheme_name,
                'plan_type': plan_type,
                'option_type': option_type,
                'series_id': str(series.id),
            })

        return {
            'total_synced': len(synced_schemes),
            'created': created_count,
            'updated': updated_count,
            'schemes': synced_schemes,
        }

    @classmethod
    def sync_nav(
        cls,
        scheme_codes: Optional[List[str]] = None,
        client: Optional[MFAPIClient] = None,
        publisher=None,
    ) -> Dict[str, Any]:
        """
        Fetches latest NAV observations from MFAPI, handles corrections idempotently,
        and publishes using authorized system publisher.
        """
        if not getattr(settings, 'MFAPI_ENABLED', True):
            return {'synced': 0, 'corrected': 0, 'errors': ['MFAPI provider is disabled in settings.']}

        mf_client = client or MFAPIClient()
        mappings = ProviderInstrumentMapping.objects.using('market_data').filter(
            provider_name='MFAPI',
            is_primary=True,
        )
        if scheme_codes:
            mappings = mappings.filter(provider_symbol__in=[str(sc).strip() for sc in scheme_codes])

        mapping_list = list(mappings)
        if not mapping_list:
            return {'synced': 0, 'corrected': 0, 'errors': ['No configured MFAPI mappings found']}

        published_count = 0
        corrected_count = 0
        errors = []
        pub = publisher or SystemPublisher()

        for mapping in mapping_list:
            scheme_code = mapping.provider_symbol
            instrument_id = mapping.instrument_id
            try:
                raw = mf_client.get_scheme(scheme_code)
                data_list = raw.get('data') or []
                if not data_list:
                    continue

                nav_entries = serialize_nav_data(data_list)
                if not nav_entries:
                    continue

                # The latest entry is the last element after chronological sorting
                latest = nav_entries[-1]
                prev = nav_entries[-2] if len(nav_entries) >= 2 else None

                series = MarketDataSeries.objects.using('market_data').filter(
                    instrument_id=instrument_id,
                    source='MFAPI',
                    price_type=PriceType.NAV,
                    currency='INR',
                    unit=QuotationUnit.UNITS,
                ).first()

                if not series:
                    series, _ = MarketDataSeries.objects.using('market_data').get_or_create(
                        instrument_id=instrument_id,
                        exchange='AMFI',
                        source='MFAPI',
                        price_type=PriceType.NAV,
                        currency='INR',
                        unit=QuotationUnit.UNITS,
                        pricing_methodology='OFFICIAL_NAV',
                        adjustment_methodology='RAW',
                        defaults={'description': f'Official NAV series for scheme {scheme_code}'},
                    )

                dt = latest['timestamp']
                nav_val = round(latest['nav'], 4)
                if nav_val <= 0:
                    continue

                notes_dict = {}
                if prev:
                    change_amt = round(latest['nav'] - prev['nav'], 4)
                    change_pct = (change_amt / prev['nav'] * Decimal('100')) if prev['nav'] > 0 else Decimal('0')
                    # Accurately labeled: change since previous NAV
                    notes_dict['change_since_prev_nav'] = str(change_amt)
                    notes_dict['change_percent_since_prev_nav'] = str(round(change_pct, 4))
                    notes_dict['change_amount_24h'] = str(change_amt)
                    notes_dict['change_24h'] = str(round(change_pct, 4))

                meta_info = serialize_scheme_meta(raw.get('meta') or {})
                notes_dict.update({
                    'fund_house': meta_info['fund_house'],
                    'plan_type': meta_info['plan_type'],
                    'option_type': meta_info['option_type'],
                })

                # Check if observation for exact series and effective_at already exists
                existing = PriceObservation.objects.using('market_data').filter(
                    instrument_id=instrument_id,
                    series=series,
                    effective_at=dt,
                    source='MFAPI',
                    status=ObservationStatus.PUBLISHED,
                ).order_by('-published_at').first()

                if existing:
                    if existing.value == nav_val:
                        # Identical NAV already published: skip safely
                        continue

                    # Provider correction detected: preserve original and publish correction
                    correction_obs = PriceObservation(
                        instrument_id=instrument_id,
                        series=series,
                        price_type=PriceType.NAV,
                        value=nav_val,
                        open_price=nav_val,
                        high_price=nav_val,
                        low_price=nav_val,
                        currency='INR',
                        unit=QuotationUnit.UNITS,
                        effective_at=dt,
                        source='MFAPI',
                        source_reference=f'https://www.mfapi.in/mf/{scheme_code}',
                        notes=json.dumps(notes_dict),
                        status=ObservationStatus.DRAFT,
                        trust_class=TrustClass.CORRECTED,
                        is_synthetic=False,
                        correction_of=existing,
                        correction_reason=f"Provider NAV correction from {existing.value} to {nav_val}",
                        recorded_by_id=getattr(pub, 'id', None),
                    )
                    correction_obs.save(using='market_data')
                    correction_obs.status = ObservationStatus.PENDING_REVIEW
                    correction_obs.save(using='market_data', update_fields=['status', 'updated_at'])
                    correction_obs.publish(pub)
                    corrected_count += 1
                    continue

                # Ingestion through authorized publication lifecycle
                obs = PriceObservation(
                    instrument_id=instrument_id,
                    series=series,
                    price_type=PriceType.NAV,
                    value=nav_val,
                    open_price=nav_val,
                    high_price=nav_val,
                    low_price=nav_val,
                    currency='INR',
                    unit=QuotationUnit.UNITS,
                    effective_at=dt,
                    source='MFAPI',
                    source_reference=f'https://www.mfapi.in/mf/{scheme_code}',
                    notes=json.dumps(notes_dict),
                    status=ObservationStatus.DRAFT,
                    trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
                    is_synthetic=False,
                    recorded_by_id=getattr(pub, 'id', None),
                )
                obs.save(using='market_data')
                obs.status = ObservationStatus.PENDING_REVIEW
                obs.save(using='market_data', update_fields=['status', 'updated_at'])
                obs.publish(pub)
                published_count += 1
            except (MFAPINotFoundError, MFAPIError) as e:
                logger.error("MFAPI fetch error for scheme %s: %s", scheme_code, e)
                errors.append(f"{scheme_code}: {e!s}")
            except Exception as e:
                logger.error("Failed to sync NAV for scheme %s: %s", scheme_code, e)
                errors.append(f"{scheme_code}: {e!s}")

        return {
            'synced': published_count,
            'corrected': corrected_count,
            'errors': errors,
        }

    @classmethod
    def backfill_history(
        cls,
        scheme_code: str,
        days: Optional[int] = 365,
        client: Optional[MFAPIClient] = None,
        publisher=None,
    ) -> int:
        """
        Backfills historical daily NAV observations for a mutual fund scheme.
        Supports bounded batches, incremental imports, and authorized publication.
        """
        if not getattr(settings, 'MFAPI_ENABLED', True):
            raise ValueError("MFAPI provider is disabled in settings.")

        if days is not None and days <= 0:
            raise ValueError("days parameter must be a positive integer.")

        mf_client = client or MFAPIClient()
        code = str(scheme_code).strip()
        mapping = ProviderInstrumentMapping.objects.using('market_data').filter(
            provider_name='MFAPI',
            provider_symbol=code,
        ).first()

        if not mapping:
            raise ValueError(f"No mapping found for scheme code: {code}")

        instrument_id = mapping.instrument_id
        series, _ = MarketDataSeries.objects.using('market_data').get_or_create(
            instrument_id=instrument_id,
            exchange='AMFI',
            source='MFAPI',
            price_type=PriceType.NAV,
            currency='INR',
            unit=QuotationUnit.UNITS,
            pricing_methodology='OFFICIAL_NAV',
            adjustment_methodology='RAW',
            defaults={'description': f'Official NAV series for scheme {code}'},
        )

        raw = mf_client.get_scheme(code)
        nav_entries = serialize_nav_data(raw.get('data') or [])

        # Filter to requested number of records if specified
        if days and len(nav_entries) > days:
            nav_entries = nav_entries[-days:]

        existing_dts = set(
            PriceObservation.objects.using('market_data')
            .filter(
                instrument_id=instrument_id,
                series=series,
                source='MFAPI',
                status=ObservationStatus.PUBLISHED,
            )
            .values_list('effective_at', flat=True)
        )

        pub = publisher or SystemPublisher()
        created_count = 0

        for item in nav_entries:
            dt = item['timestamp']
            if dt in existing_dts:
                continue
            existing_dts.add(dt)

            nav_val = round(item['nav'], 4)
            if nav_val <= 0:
                continue

            obs = PriceObservation(
                instrument_id=instrument_id,
                series=series,
                price_type=PriceType.NAV,
                value=nav_val,
                open_price=nav_val,
                high_price=nav_val,
                low_price=nav_val,
                currency='INR',
                unit=QuotationUnit.UNITS,
                effective_at=dt,
                source='MFAPI',
                source_reference=f'https://www.mfapi.in/mf/{code}',
                status=ObservationStatus.DRAFT,
                trust_class=TrustClass.VERIFIED_PERMITTED_SECONDARY,
                is_synthetic=False,
                recorded_by_id=getattr(pub, 'id', None),
            )
            obs.save(using='market_data')
            obs.status = ObservationStatus.PENDING_REVIEW
            obs.save(using='market_data', update_fields=['status', 'updated_at'])
            obs.publish(pub)
            created_count += 1

        return created_count

    _PLAN_NOISE_RE = re.compile(
        r'\b(direct|regular|growth|idcw|dividend|reinvestment|payout|bonus|option|plan|fund\s*-\s*)\b',
        re.IGNORECASE,
    )
    _NON_ALNUM_RE = re.compile(r'[^a-z0-9]+')
    _SEBI_RENAMES: Tuple[Tuple[str, str], ...] = (
        ('hdfc top 100', 'hdfc large cap'),
        ('axis bluechip', 'axis large cap'),
        ('sbi bluechip', 'sbi large cap'),
        ('mirae asset bluechip', 'mirae asset large & midcap'),
    )

    @classmethod
    def _normalize_fund_family_name(cls, scheme_name: str) -> str:
        text = str(scheme_name or '').strip()
        text = re.sub(r'\(.*?\)', ' ', text)
        text = cls._PLAN_NOISE_RE.sub(' ', text)
        text = text.replace('-', ' ')
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    @classmethod
    def _build_groww_queries(cls, scheme_name: str) -> List[str]:
        base = cls._normalize_fund_family_name(scheme_name)
        queries: List[str] = []
        if base:
            lowered = base.lower()
            for old_name, new_name in cls._SEBI_RENAMES:
                if old_name in lowered:
                    queries.append(re.sub(old_name, new_name, lowered, flags=re.IGNORECASE).title())
            queries.append(base)
        raw_clean = re.sub(r'\s+', ' ', str(scheme_name or '').strip())
        if raw_clean and raw_clean not in queries:
            queries.append(raw_clean)
        # Deduplicate while preserving order
        seen = set()
        return [q for q in queries if not (q.lower() in seen or seen.add(q.lower()))]

    @classmethod
    def _normalize_asset_bucket(cls, nature_name: Any, inst_name: Any, company_name: Any) -> Tuple[str, str]:
        nature = str(nature_name or '').strip().upper()
        inst = str(inst_name or '').strip().upper()
        comp = str(company_name or '').strip().upper()
        cash_markers = ('TREPS', 'TREP', 'CBLO', 'REVERSE REPO', 'NET RECEIVABLE', 'CURRENT ASSET', 'CASH', 'MARGIN')
        if any(m in inst or m in comp for m in cash_markers) or 'CASH' in nature:
            return 'CASH', 'Cash & Equivalents'
        if 'DEBT' in nature or any(m in inst for m in ('BOND', 'DEBENTURE', 'G-SEC', 'TBILL', 'TREASURY', 'CP', 'CD', 'NCD', 'GOI', 'SDL')):
            return 'DEBT', 'Debt'
        if 'EQUITY' in nature or 'EQUITY' in inst or 'SHARES' in inst or 'ADR' in inst or 'FOREIGN' in inst:
            return 'EQUITY', 'Equity'
        return 'OTHER', 'Other'

    @classmethod
    def _normalize_groww_composition(cls, detail: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        raw_holdings = detail.get('holdings') or []
        if not raw_holdings:
            return None

        holdings: List[Dict[str, Any]] = []
        asset_totals: Dict[str, float] = {}
        sector_totals: Dict[str, float] = {}
        as_of_date: Optional[str] = None

        for item in raw_holdings:
            if not isinstance(item, dict):
                continue
            name = str(item.get('company_name') or item.get('instrument_name') or '').strip()
            if not name:
                continue
            raw_pct = item.get('corpus_per')
            try:
                pct = float(raw_pct) if raw_pct is not None else 0.0
            except (TypeError, ValueError):
                pct = 0.0
            if pct <= 0:
                continue

            if not as_of_date and item.get('portfolio_date'):
                as_of_date = str(item['portfolio_date'])[:10]

            asset_code, asset_label = cls._normalize_asset_bucket(
                item.get('nature_name'),
                item.get('instrument_name'),
                name,
            )
            sector = str(item.get('sector_name') or '').strip()
            instrument_type = str(item.get('instrument_name') or asset_label).strip()
            rating = str(item.get('rating') or '').strip() or None

            mv = item.get('market_value')
            try:
                mv_val = round(float(mv), 2) if mv is not None else None
            except (TypeError, ValueError):
                mv_val = None

            holdings.append({
                'name': name,
                'asset_type': asset_code,
                'instrument_type': instrument_type,
                'sector': sector or None,
                'rating': rating,
                'percentage': round(pct, 2),
                'market_value_cr': mv_val,
            })

            asset_totals[asset_label] = asset_totals.get(asset_label, 0.0) + pct
            if sector and asset_code == 'EQUITY':
                sector_totals[sector] = sector_totals.get(sector, 0.0) + pct

        if not holdings:
            return None

        holdings.sort(key=lambda h: h['percentage'], reverse=True)
        asset_allocation = [
            {'name': label, 'percentage': round(val, 2)}
            for label, val in sorted(asset_totals.items(), key=lambda kv: kv[1], reverse=True)
            if val > 0
        ]
        sorted_sectors = sorted(sector_totals.items(), key=lambda kv: kv[1], reverse=True)
        sector_allocation = [
            {'name': sec, 'percentage': round(val, 2)}
            for sec, val in sorted_sectors[:15]
            if val > 0
        ]
        other_sector_sum = sum(val for _, val in sorted_sectors[15:] if val > 0)
        if other_sector_sum >= 0.05:
            sector_allocation.append({'name': 'Other Sectors', 'percentage': round(other_sector_sum, 2)})

        def _num_or_none(val: Any) -> Optional[float]:
            try:
                return round(float(val), 2) if val is not None and val != '' else None
            except (TypeError, ValueError):
                return None

        return {
            'as_of_date': as_of_date,
            'source': 'GROWW',
            'fund_house': str(detail.get('fund_house') or detail.get('amc') or '').strip() or None,
            'category': str(detail.get('category') or '').strip() or None,
            'sub_category': str(detail.get('sub_category') or '').strip() or None,
            'benchmark': str(detail.get('benchmark_name') or detail.get('benchmark') or '').strip() or None,
            'aum_cr': _num_or_none(detail.get('aum')),
            'expense_ratio_pct': _num_or_none(detail.get('expense_ratio')),
            'fund_manager': str(detail.get('fund_manager') or '').strip() or None,
            'risk_level': str(detail.get('crisil_rating') or '').strip() or None,
            'portfolio_turnover': _num_or_none(detail.get('portfolio_turnover')),
            'total_holdings': len(holdings),
            'asset_allocation': asset_allocation,
            'sector_allocation': sector_allocation,
            'holdings': holdings,
        }

    @classmethod
    def _normalize_yahoo_composition(cls, summary: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        th = summary.get('topHoldings') or {}
        raw_holdings = th.get('holdings') or []
        if not raw_holdings:
            return None

        def _raw_pct(obj: Any) -> float:
            if isinstance(obj, dict):
                obj = obj.get('raw')
            try:
                return round(float(obj) * 100.0, 2) if obj is not None else 0.0
            except (TypeError, ValueError):
                return 0.0

        holdings: List[Dict[str, Any]] = []
        for item in raw_holdings:
            name = str(item.get('holdingName') or item.get('symbol') or '').strip()
            pct = _raw_pct(item.get('holdingPercent'))
            if name and pct > 0:
                holdings.append({
                    'name': name,
                    'asset_type': 'EQUITY',
                    'instrument_type': 'Equity',
                    'sector': None,
                    'rating': None,
                    'percentage': pct,
                    'market_value_cr': None,
                })
        if not holdings:
            return None

        asset_allocation = []
        for key, label in (
            ('stockPosition', 'Equity'),
            ('bondPosition', 'Debt'),
            ('cashPosition', 'Cash & Equivalents'),
            ('preferredPosition', 'Preferred'),
            ('convertiblePosition', 'Convertible'),
            ('otherPosition', 'Other'),
        ):
            pct = _raw_pct(th.get(key))
            if pct > 0:
                asset_allocation.append({'name': label, 'percentage': pct})
        asset_allocation.sort(key=lambda a: a['percentage'], reverse=True)

        sector_allocation = []
        for item in th.get('sectorWeightings') or []:
            if not isinstance(item, dict):
                continue
            for sec_key, sec_val in item.items():
                pct = _raw_pct(sec_val)
                if pct > 0:
                    sector_allocation.append({
                        'name': sec_key.replace('_', ' ').title(),
                        'percentage': pct,
                    })
        sector_allocation.sort(key=lambda s: s['percentage'], reverse=True)

        fp = summary.get('fundProfile') or {}
        return {
            'as_of_date': None,
            'source': 'YAHOO_FINANCE',
            'fund_house': str(fp.get('family') or '').strip() or None,
            'category': str(fp.get('categoryName') or '').strip() or None,
            'sub_category': None,
            'benchmark': None,
            'aum_cr': None,
            'expense_ratio_pct': None,
            'fund_manager': None,
            'risk_level': None,
            'portfolio_turnover': None,
            'total_holdings': len(holdings),
            'asset_allocation': asset_allocation,
            'sector_allocation': sector_allocation,
            'holdings': holdings,
        }

    @classmethod
    def _fetch_groww_json(cls, url: str, ssl_ctx: Any, timeout: int = 12) -> Dict[str, Any]:
        from apps.market_data.services.http_security import (
            loads_strict_json,
            read_bounded_bytes,
            safe_urlopen,
        )

        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'},
        )
        with safe_urlopen(req, allowed_hosts=('groww.in', 'www.groww.in'), context=ssl_ctx, timeout=timeout) as resp:
            raw = read_bounded_bytes(resp, max_bytes=2 * 1024 * 1024).decode('utf-8')
            return loads_strict_json(raw)

    @classmethod
    def _fetch_composition_from_groww(
        cls,
        instrument: Instrument,
        ssl_ctx: Any,
        detail_cache: Dict[str, Optional[Dict[str, Any]]],
    ) -> Optional[Dict[str, Any]]:
        queries = cls._build_groww_queries(instrument.name)
        target_tokens = set(cls._NON_ALNUM_RE.sub(' ', cls._normalize_fund_family_name(instrument.name).lower()).split())
        for old_name, new_name in cls._SEBI_RENAMES:
            if old_name in instrument.name.lower():
                target_tokens = set(cls._NON_ALNUM_RE.sub(' ', new_name).split())

        candidate_ids: List[str] = []
        seen_ids = set()
        for q in queries:
            search_url = (
                'https://groww.in/v1/api/search/v3/query/global/st_p_query'
                f'?page=0&size=8&query={urllib.parse.quote(q, safe="")}'
            )
            try:
                res = cls._fetch_groww_json(search_url, ssl_ctx)
            except Exception:
                continue
            hits = [
                h for h in (res.get('data', {}).get('content') or [])
                if h.get('entity_type') == 'Scheme' and h.get('search_id')
            ]
            # Rank hits avoiding unrelated "Ex Top 100" / "SIF" / "Long Short" products
            def _hit_score(h: Dict[str, Any]) -> Tuple[int, int]:
                title_lower = str(h.get('title') or '').lower()
                penalty = 0
                if 'sif' in title_lower or 'ex top' in title_lower or 'long short' in title_lower:
                    penalty -= 10
                if 'etf' in title_lower and 'etf' not in instrument.name.lower():
                    penalty -= 10
                hit_tokens = set(cls._NON_ALNUM_RE.sub(' ', title_lower).split())
                overlap = len(target_tokens & hit_tokens)
                direct_bonus = 1 if 'direct' in title_lower else 0
                return (penalty * 100 + overlap * 10 + direct_bonus, -len(title_lower))

            hits.sort(key=_hit_score, reverse=True)
            for h in hits[:3]:
                sid = str(h['search_id'])
                if sid not in seen_ids:
                    seen_ids.add(sid)
                    candidate_ids.append(sid)

        for sid in candidate_ids:
            if sid in detail_cache:
                comp = detail_cache[sid]
            else:
                comp = None
                try:
                    raw_detail = cls._fetch_groww_json(
                        f'https://groww.in/v1/api/data/mf/web/v4/scheme/search/{urllib.parse.quote(sid, safe="")}',
                        ssl_ctx,
                    )
                    comp = cls._normalize_groww_composition(raw_detail)
                except Exception:
                    comp = None
                detail_cache[sid] = comp
            if comp and comp.get('holdings'):
                return comp
        return None

    @classmethod
    def sync_composition(
        cls,
        scheme_codes: Optional[List[str]] = None,
        limit: Optional[int] = None,
        yahoo_session=None,
    ) -> Dict[str, Any]:
        """
        Sync underlying portfolio components and composition (holdings, asset mix,
        sector allocation) for active MUTUAL_FUND instruments into InstrumentReferenceData.
        """
        from apps.market_data.services.fundamentals import (
            YahooFinanceSession,
            bulk_upsert_instrument_reference_data,
            get_ssl_context,
        )

        qs = Instrument.objects.using('default').filter(
            asset_class=AssetClass.MUTUAL_FUND,
            is_active=True,
        ).order_by('symbol')
        if scheme_codes:
            cleaned = [str(c).strip() for c in scheme_codes if str(c).strip()]
            qs = qs.filter(Q(scheme_code__in=cleaned) | Q(symbol__in=cleaned))
        if limit and limit > 0:
            qs = qs[:limit]

        instruments = list(qs)
        if not instruments:
            return {'total': 0, 'synced': 0, 'created': 0, 'updated': 0, 'errors': []}

        ssl_ctx = get_ssl_context()
        detail_cache: Dict[str, Optional[Dict[str, Any]]] = {}
        family_cache: Dict[str, Optional[Dict[str, Any]]] = {}
        entries: List[Dict[str, Any]] = []
        errors: List[str] = []
        yahoo = yahoo_session

        for inst in instruments:
            family_key = '|'.join(cls._build_groww_queries(inst.name)[:1]).lower() or inst.symbol
            comp = family_cache.get(family_key)
            if family_key not in family_cache:
                comp = cls._fetch_composition_from_groww(inst, ssl_ctx, detail_cache)
                if comp is None and inst.isin:
                    try:
                        if yahoo is None:
                            yahoo = YahooFinanceSession()
                        y_hits = yahoo.search(inst.isin)
                        mf_sym = next(
                            (q.get('symbol') for q in y_hits if q.get('quoteType') == 'MUTUALFUND' and q.get('symbol')),
                            None,
                        )
                        if mf_sym:
                            summary = yahoo.fetch_quote_summary(mf_sym, ('topHoldings', 'fundProfile'))
                            comp = cls._normalize_yahoo_composition(summary)
                    except Exception as exc:
                        logger.warning('Yahoo MF fallback failed for %s: %s', inst.symbol, exc)
                family_cache[family_key] = comp

            if comp:
                entries.append({
                    'instrument_id': inst.id,
                    'asset_class': AssetClass.MUTUAL_FUND,
                    'sector': comp.get('category') or 'Mutual Fund',
                    'industry': comp.get('sub_category') or '',
                    'details_patch': {'composition': comp},
                })
            else:
                errors.append(f"{inst.symbol}: No composition data found")

        stats = bulk_upsert_instrument_reference_data(entries)
        return {
            'total': len(instruments),
            'synced': len(entries),
            'errors': errors,
            **stats,
        }
