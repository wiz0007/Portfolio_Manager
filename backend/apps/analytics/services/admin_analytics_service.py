"""
Admin-grade analytics and monitoring queries with explicit separation between
genuine registered users and synthetic demo accounts.
"""
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from django.db import connections
from django.db.models import Count, Q, QuerySet
from django.utils import timezone as dj_timezone

from apps.analytics.services.financial_completeness import (
    CompletenessTracker,
    FinancialCompletenessService,
)
from apps.analytics.services.financial_math import quantize_currency, to_decimal
from apps.analytics.services.fx_service import FXConversionService
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.valuations import InvestmentValuation
from apps.market_data.models.coverage import InstrumentCoverage
from apps.market_data.models.instrument import Instrument
from apps.market_data.models.observation import ObservationStatus, PriceObservation
from apps.market_data.services.price_resolver import PriceResolver
from apps.market_data.services.scheduler_service import MarketDataSchedulerService
from apps.portfolios.models import Portfolio
from apps.portfolios.models.portfolio import SUPPORTED_CURRENCIES
from apps.users.models import User

MARKET_TZ = ZoneInfo('Asia/Kolkata')
DEFAULT_HISTORICAL_RANGE_DAYS = 365
MAX_HISTORICAL_RANGE_DAYS = 1826  # 5 years inclusive maximum


class AdminAnalyticsService:
    """
    Aggregates platform-wide user, portfolio, AUM, allocation, growth, and
    market-data sync metrics with strict genuine vs. demo scoping.
    """

    MODE_GENUINE_ONLY = 'GENUINE_ONLY'
    MODE_DEMO_ONLY = 'DEMO_ONLY'
    MODE_COMBINED = 'COMBINED'
    VALID_MODES = {MODE_GENUINE_ONLY, MODE_DEMO_ONLY, MODE_COMBINED}

    @staticmethod
    def validate_reporting_currency(reporting_currency: Optional[str]) -> str:
        dst_curr = (reporting_currency or 'INR').upper().strip()
        if dst_curr not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Unsupported reporting currency '{reporting_currency}'.")
        return dst_curr

    @staticmethod
    def validate_date_range(
        start_date: Optional[date],
        end_date: Optional[date],
    ) -> Tuple[date, date]:
        today_mkt = dj_timezone.now().astimezone(MARKET_TZ).date()
        eff_end = end_date or today_mkt
        if eff_end > today_mkt:
            raise ValueError('end_date cannot be in the future.')
        eff_start = start_date or (eff_end - timedelta(days=DEFAULT_HISTORICAL_RANGE_DAYS))
        if eff_start > eff_end:
            raise ValueError('start_date cannot be after end_date.')
        if (eff_end - eff_start).days > MAX_HISTORICAL_RANGE_DAYS:
            raise ValueError(
                f'Historical range cannot exceed {MAX_HISTORICAL_RANGE_DAYS} days.'
            )
        return eff_start, eff_end

    @staticmethod
    def _get_snapshot_investment_ids(inv_ids: List[Any]) -> set:
        return FinancialCompletenessService.get_snapshot_investment_ids(inv_ids)

    @staticmethod
    def _classify_valuation(raw_val: Any, has_snapshot: bool) -> str:
        state = FinancialCompletenessService.classify_valuation_state(raw_val, has_snapshot)
        if state == FinancialCompletenessService.VALUATION_MISSING:
            return 'MISSING'
        return state

    @classmethod
    def normalize_mode(cls, demo_mode: Optional[str] = None, include_demo: Optional[bool] = None) -> str:
        """Resolve explicit mode (`GENUINE_ONLY`, `DEMO_ONLY`, `COMBINED`)."""
        if demo_mode is not None:
            mode = demo_mode.upper().strip()
            if mode not in cls.VALID_MODES:
                raise ValueError(f"Unsupported demo_mode '{demo_mode}'. Expected one of {sorted(cls.VALID_MODES)}.")
            return mode
        if include_demo is True:
            return cls.MODE_COMBINED
        return cls.MODE_GENUINE_ONLY

    @classmethod
    def get_scoped_users(cls, mode: str) -> QuerySet[User]:
        qs = User.objects.using('default').all()
        if mode == cls.MODE_GENUINE_ONLY:
            return qs.filter(is_demo=False)
        if mode == cls.MODE_DEMO_ONLY:
            return qs.filter(is_demo=True)
        return qs

    @classmethod
    def _convert_to_reporting_currency(
        cls,
        amount: Decimal,
        from_currency: str,
        to_currency: str,
        eff_date: date,
        *,
        rate_cache: Optional[Dict[Tuple[str, date], Tuple[Optional[Decimal], str]]] = None,
    ) -> Tuple[Optional[Decimal], str]:
        src_curr = (from_currency or to_currency or 'INR').upper().strip()
        dst_curr = (to_currency or 'INR').upper().strip()
        if src_curr == dst_curr:
            return to_decimal(amount), 'SAME_CURRENCY'

        if rate_cache is not None:
            key = (src_curr, eff_date)
            if key not in rate_cache:
                rate, fx_status = FXConversionService.get_rate(
                    from_currency=src_curr,
                    to_currency=dst_curr,
                    as_of_date=eff_date,
                )
                rate_cache[key] = (rate, fx_status)
            rate, fx_status = rate_cache[key]
            if rate is None or fx_status == 'MISSING':
                return None, 'MISSING'
            return to_decimal(amount) * rate, fx_status

        converted, _, fx_status = FXConversionService.convert_amount(
            amount=to_decimal(amount),
            from_currency=src_curr,
            to_currency=dst_curr,
            as_of_date=eff_date,
        )
        return converted, fx_status

    @classmethod
    def get_platform_overview(
        cls,
        demo_mode: Optional[str] = None,
        include_demo: Optional[bool] = None,
        reporting_currency: str = 'INR',
        as_of_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Return user, portfolio, investment, completeness, and FX-normalized AUM summary."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        eff_date = as_of_date or dj_timezone.now().astimezone(MARKET_TZ).date()
        dst_curr = cls.validate_reporting_currency(reporting_currency)

        users_qs = cls.get_scoped_users(mode)
        user_aggs = users_qs.aggregate(
            total=Count('id'),
            genuine=Count('id', filter=Q(is_demo=False)),
            demo=Count('id', filter=Q(is_demo=True)),
        )

        portfolios_qs = Portfolio.objects.using('default').filter(user__in=users_qs)
        port_aggs = portfolios_qs.aggregate(
            total=Count('id'),
            archived=Count('id', filter=Q(is_archived=True)),
            active=Count('id', filter=Q(is_archived=False)),
        )

        inv_rows = list(
            Investment.objects.using('default')
            .filter(user__in=users_qs)
            .values('id', 'currency', 'current_value', 'is_active', 'is_visible')
        )
        snap_ids = FinancialCompletenessService.get_snapshot_investment_ids(r['id'] for r in inv_rows)
        rate_cache: Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]] = {}

        active_tracker = CompletenessTracker()
        closed_tracker = CompletenessTracker()
        hidden_count = 0

        for row in inv_rows:
            if not row['is_visible']:
                hidden_count += 1
            has_snap = row['id'] in snap_ids
            tracker = active_tracker if row['is_active'] else closed_tracker
            tracker.add_holding(
                raw_amount=row['current_value'],
                from_currency=row['currency'],
                reporting_currency=dst_curr,
                as_of_date=eff_date,
                has_snapshot=has_snap,
                rate_cache=rate_cache,
            )

        act_meta = active_tracker.to_metadata(reporting_currency=dst_curr, as_of_date=eff_date)
        cls_meta = closed_tracker.to_metadata(reporting_currency=dst_curr, as_of_date=eff_date)

        return {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'as_of_date': eff_date.isoformat(),
            'reporting_currency': dst_curr,
            'total_users': user_aggs['total'],
            'genuine_users': user_aggs['genuine'],
            'demo_users': user_aggs['demo'],
            'portfolio_count': port_aggs['total'],
            'active_portfolio_count': port_aggs['active'],
            'archived_portfolio_count': port_aggs['archived'],
            'active_investment_count': active_tracker.total_holdings_count,
            'closed_investment_count': closed_tracker.total_holdings_count,
            'hidden_investment_count': hidden_count,
            'total_aum': quantize_currency(active_tracker.total_amount),
            'closed_aum': quantize_currency(closed_tracker.total_amount),
            'closed_last_recorded_valuation': quantize_currency(closed_tracker.total_amount),
            'valuation_status': act_meta['valuation_status'],
            'is_complete': act_meta['is_complete'],
            'total_holdings_count': act_meta['total_holdings_count'],
            'verified_holdings_count': act_meta['verified_holdings_count'],
            'unverified_valuation_count': act_meta['unverified_valuation_count'],
            'missing_valuation_count': act_meta['missing_valuation_count'],
            'missing_fx_count': act_meta['missing_fx_count'],
            'unconverted_holdings_count': act_meta['unconverted_holdings_count'],
            'included_holding_count': act_meta['included_holding_count'],
            'excluded_holding_count': act_meta['excluded_holding_count'],
            'missing_fx_currencies': act_meta['missing_fx_currencies'],
            'stale_fx_holdings_count': act_meta['stale_fx_holdings_count'],
            'stale_fx_currencies': act_meta['stale_fx_currencies'],
            'active_valuation_completeness': act_meta,
            'closed_valuation_completeness': cls_meta,
        }

    @classmethod
    def get_asset_category_distribution(
        cls,
        demo_mode: Optional[str] = None,
        include_demo: Optional[bool] = None,
        reporting_currency: str = 'INR',
        as_of_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Aggregate FX-normalized market value and counts across asset categories."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        eff_date = as_of_date or dj_timezone.now().astimezone(MARKET_TZ).date()
        dst_curr = cls.validate_reporting_currency(reporting_currency)

        users_qs = cls.get_scoped_users(mode)
        inv_rows = list(
            Investment.objects.using('default')
            .filter(user__in=users_qs, is_active=True)
            .values('id', 'category', 'currency', 'current_value', 'user_id')
        )
        snap_ids = FinancialCompletenessService.get_snapshot_investment_ids(r['id'] for r in inv_rows)
        rate_cache: Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]] = {}

        tracker = CompletenessTracker()
        cat_labels = dict(AssetCategory.choices)
        buckets: Dict[str, Dict[str, Any]] = {}

        for row in inv_rows:
            converted, _val_state, _fx_state = tracker.add_holding(
                raw_amount=row['current_value'],
                from_currency=row['currency'],
                reporting_currency=dst_curr,
                as_of_date=eff_date,
                has_snapshot=(row['id'] in snap_ids),
                rate_cache=rate_cache,
            )
            if converted is None:
                continue

            key = row['category']
            if key not in buckets:
                buckets[key] = {
                    'key': key,
                    'name': cat_labels.get(key, key.replace('_', ' ').title()),
                    'market_value': Decimal('0.00'),
                    'holding_count': 0,
                    'user_ids': set(),
                }
            buckets[key]['market_value'] += converted
            buckets[key]['holding_count'] += 1
            buckets[key]['user_ids'].add(row['user_id'])

        grand_total = tracker.total_amount
        categories = []
        for item in sorted(buckets.values(), key=lambda x: x['market_value'], reverse=True):
            pct = (
                ((item['market_value'] / grand_total) * Decimal('100')).quantize(Decimal('0.01'))
                if grand_total > 0
                else Decimal('0.00')
            )
            categories.append({
                'key': item['key'],
                'name': item['name'],
                'market_value': quantize_currency(item['market_value']),
                'percentage': pct,
                'holding_count': item['holding_count'],
                'user_count': len(item['user_ids']),
            })

        meta = tracker.to_metadata(reporting_currency=dst_curr, as_of_date=eff_date)
        denominator_scope = (
            'CONVERTED_ACTIVE_HOLDINGS'
            if meta['is_complete']
            else 'PARTIAL_CONVERTED_ACTIVE_HOLDINGS'
        )
        return {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'as_of_date': eff_date.isoformat(),
            'reporting_currency': dst_curr,
            'denominator_scope': denominator_scope,
            'is_complete': meta['is_complete'],
            'valuation_status': meta['valuation_status'],
            'total_aum': quantize_currency(grand_total),
            'total_holdings_count': meta['total_holdings_count'],
            'verified_holdings_count': meta['verified_holdings_count'],
            'unverified_valuation_count': meta['unverified_valuation_count'],
            'missing_valuation_count': meta['missing_valuation_count'],
            'missing_fx_count': meta['missing_fx_count'],
            'unconverted_holdings_count': meta['unconverted_holdings_count'],
            'included_holding_count': meta['included_holding_count'],
            'excluded_holding_count': meta['excluded_holding_count'],
            'stale_fx_holdings_count': meta['stale_fx_holdings_count'],
            'missing_fx_currencies': meta['missing_fx_currencies'],
            'stale_fx_currencies': meta['stale_fx_currencies'],
            'categories': categories,
        }

    @classmethod
    def get_historical_portfolio_growth(
        cls,
        demo_mode: Optional[str] = None,
        include_demo: Optional[bool] = None,
        reporting_currency: str = 'INR',
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Reconstruct FX-normalized aggregate AUM timeline across valuation dates with pre-range baseline."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        valid_start, eff_end = cls.validate_date_range(start_date, end_date)
        dst_curr = cls.validate_reporting_currency(reporting_currency)

        users_qs = cls.get_scoped_users(mode)
        investments = list(
            Investment.objects.using('default')
            .filter(user__in=users_qs, is_active=True)
            .only('id', 'user_id', 'currency')
        )
        inv_map = {inv.id: inv for inv in investments}
        base_meta = {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'reporting_currency': dst_curr,
            'start_date': valid_start.isoformat(),
            'end_date': eff_end.isoformat(),
            'scope': 'CURRENTLY_ACTIVE_HOLDINGS_RECORDED_VALUATIONS',
            'valuation_nature': 'RECORDED_VALUATION_SNAPSHOTS',
            'baseline_snapshot_count': 0,
            'active_holdings_count': len(inv_map),
            'missing_snapshot_holdings_count': 0,
            'unverified_valuation_count': 0,
            'missing_fx_holdings_count': 0,
            'is_complete': True,
            'unconverted_series_points': 0,
            'series': [],
        }
        if not inv_map:
            return base_meta

        # Pre-populate baseline snapshots recorded BEFORE valid_start using incremental currency subtotals.
        latest_per_holding: Dict[Any, Tuple[Decimal, str]] = {}
        subtotal_by_curr: Dict[str, Decimal] = defaultdict(lambda: Decimal('0.0000'))
        count_by_curr: Dict[str, int] = defaultdict(int)
        user_curr_counts: Dict[str, Dict[Any, int]] = defaultdict(lambda: defaultdict(int))
        active_users_all: Dict[Any, int] = defaultdict(int)
        seen_currencies = {inv.currency or dst_curr for inv in investments} | {dst_curr}

        def _apply_snapshot_delta(inv_id: Any, new_amt: Decimal, new_curr_raw: Optional[str]) -> None:
            new_curr = (new_curr_raw or dst_curr).upper().strip()
            seen_currencies.add(new_curr)
            uid = inv_map[inv_id].user_id
            prev = latest_per_holding.get(inv_id)
            if prev is not None:
                old_amt, old_curr = prev
                subtotal_by_curr[old_curr] -= old_amt
                count_by_curr[old_curr] -= 1
                if count_by_curr[old_curr] <= 0:
                    count_by_curr.pop(old_curr, None)
                    subtotal_by_curr.pop(old_curr, None)
                uc_old = user_curr_counts[old_curr]
                uc_old[uid] -= 1
                if uc_old[uid] <= 0:
                    del uc_old[uid]
                if not uc_old:
                    user_curr_counts.pop(old_curr, None)
            else:
                active_users_all[uid] += 1

            latest_per_holding[inv_id] = (new_amt, new_curr)
            subtotal_by_curr[new_curr] += new_amt
            count_by_curr[new_curr] += 1
            user_curr_counts[new_curr][uid] += 1

        pre_qs = (
            InvestmentValuation.objects.using('default')
            .filter(investment_id__in=list(inv_map.keys()), valuation_date__lt=valid_start)
            .order_by('investment_id', '-valuation_date', '-created_at', '-id')
        )
        if connections['default'].vendor == 'postgresql':
            for v in pre_qs.distinct('investment_id').values('investment_id', 'amount', 'currency'):
                _apply_snapshot_delta(v['investment_id'], to_decimal(v['amount']), v['currency'])
        else:
            seen_pre_ids = set()
            for v in pre_qs.values('investment_id', 'amount', 'currency').iterator(chunk_size=500):
                iid = v['investment_id']
                if iid not in seen_pre_ids:
                    seen_pre_ids.add(iid)
                    _apply_snapshot_delta(iid, to_decimal(v['amount']), v['currency'])

        baseline_count = len(latest_per_holding)
        holdings_with_history = set(latest_per_holding.keys())

        val_qs = (
            InvestmentValuation.objects.using('default')
            .filter(
                investment_id__in=list(inv_map.keys()),
                valuation_date__gte=valid_start,
                valuation_date__lte=eff_end,
            )
            .order_by('valuation_date', 'created_at', 'id')
            .values('investment_id', 'valuation_date', 'amount', 'currency')
        )

        # Peek first valuation currency set + preload FX rates in a single SQL query (no O(D*C) RTT).
        in_range_currencies = set(
            InvestmentValuation.objects.using('default')
            .filter(
                investment_id__in=list(inv_map.keys()),
                valuation_date__gte=valid_start,
                valuation_date__lte=eff_end,
            )
            .values_list('currency', flat=True)
            .distinct()
        )
        seen_currencies |= {(c or dst_curr).upper().strip() for c in in_range_currencies}
        fx_lookup = FXConversionService.build_rate_lookup(
            seen_currencies, dst_curr, valid_start, eff_end
        )

        series: List[Dict[str, Any]] = []
        unconverted_points = 0
        latest_missing_fx_count = 0

        def _emit_point(point_date: date) -> None:
            nonlocal unconverted_points, latest_missing_fx_count
            total_val = Decimal('0.00')
            unconverted = 0
            converted_currencies: List[str] = []

            for curr, sub_amt in subtotal_by_curr.items():
                rate, fx_status = fx_lookup(curr, point_date)
                if rate is None or fx_status == 'MISSING':
                    unconverted += count_by_curr.get(curr, 0)
                else:
                    total_val += sub_amt * rate
                    converted_currencies.append(curr)

            if unconverted == 0:
                active_users_count = len(active_users_all)
            else:
                valued_users = set()
                for curr in converted_currencies:
                    valued_users.update(user_curr_counts.get(curr, {}).keys())
                active_users_count = len(valued_users)

            if unconverted > 0:
                unconverted_points += 1
            latest_missing_fx_count = unconverted

            series.append({
                'date': point_date.isoformat(),
                'total_aum': quantize_currency(total_val),
                'valued_holdings_count': len(latest_per_holding),
                'active_users_count': active_users_count,
                'unconverted_holdings_count': unconverted,
            })

        current_date: Optional[date] = None
        baseline_emitted = False

        for v in val_qs.iterator(chunk_size=1000):
            v_date = v['valuation_date']
            if current_date is None:
                if latest_per_holding and v_date > valid_start:
                    _emit_point(valid_start)
                baseline_emitted = True
                current_date = v_date
            elif v_date != current_date:
                _emit_point(current_date)
                current_date = v_date

            holdings_with_history.add(v['investment_id'])
            _apply_snapshot_delta(v['investment_id'], to_decimal(v['amount']), v['currency'])

        if current_date is not None:
            _emit_point(current_date)
        elif not baseline_emitted and latest_per_holding:
            _emit_point(valid_start)

        missing_snapshot_holdings_count = len(inv_map) - len(holdings_with_history)
        if not series:
            base_meta['missing_snapshot_holdings_count'] = missing_snapshot_holdings_count
            base_meta['unverified_valuation_count'] = missing_snapshot_holdings_count
            base_meta['is_complete'] = missing_snapshot_holdings_count == 0
            return base_meta

        base_meta['baseline_snapshot_count'] = baseline_count
        base_meta['missing_snapshot_holdings_count'] = missing_snapshot_holdings_count
        base_meta['unverified_valuation_count'] = missing_snapshot_holdings_count
        base_meta['missing_fx_holdings_count'] = latest_missing_fx_count
        base_meta['unconverted_series_points'] = unconverted_points
        base_meta['is_complete'] = (
            unconverted_points == 0 and missing_snapshot_holdings_count == 0
        )
        base_meta['series'] = series
        return base_meta

    @classmethod
    def get_user_portfolio_distribution(
        cls,
        demo_mode: Optional[str] = None,
        include_demo: Optional[bool] = None,
        reporting_currency: str = 'INR',
        as_of_date: Optional[date] = None,
        include_user_rows: bool = True,
    ) -> Dict[str, Any]:
        """Compute aggregate wealth-tier and portfolio-size distributions (with incomplete FX isolation)."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        eff_date = as_of_date or dj_timezone.now().astimezone(MARKET_TZ).date()
        dst_curr = cls.validate_reporting_currency(reporting_currency)

        user_fields = ('id', 'email', 'full_name', 'is_demo', 'date_joined') if include_user_rows else ('id', 'is_demo')
        users = list(cls.get_scoped_users(mode).values(*user_fields))
        portfolio_counts: Dict[Any, int] = {
            row['user_id']: row['c']
            for row in Portfolio.objects.using('default')
            .filter(user_id__in=[u['id'] for u in users])
            .values('user_id')
            .annotate(c=Count('id'))
        }

        user_totals: Dict[Any, Dict[str, Any]] = {}
        for u in users:
            uid = u['id']
            entry = {
                'user_id': str(uid),
                'portfolio_count': portfolio_counts.get(uid, 0),
                'tracker': CompletenessTracker(),
            }
            if include_user_rows:
                entry.update({
                    'email': u['email'],
                    'full_name': u['full_name'],
                    'is_demo': u['is_demo'],
                    'date_joined': u['date_joined'].isoformat() if u['date_joined'] else None,
                })
            user_totals[uid] = entry

        inv_rows = list(
            Investment.objects.using('default')
            .filter(user_id__in=list(user_totals.keys()), is_active=True)
            .values('id', 'user_id', 'current_value', 'currency')
        )
        snap_ids = FinancialCompletenessService.get_snapshot_investment_ids(r['id'] for r in inv_rows)
        rate_cache: Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]] = {}

        for row in inv_rows:
            entry = user_totals.get(row['user_id'])
            if entry is None:
                continue
            entry['tracker'].add_holding(
                raw_amount=row['current_value'],
                from_currency=row['currency'],
                reporting_currency=dst_curr,
                as_of_date=eff_date,
                has_snapshot=(row['id'] in snap_ids),
                rate_cache=rate_cache,
            )

        tiers = {
            'no_holdings': 0,
            'under_5L': 0,
            '5L_to_25L': 0,
            '25L_to_1Cr': 0,
            '1Cr_plus': 0,
            'incomplete': 0,
        }
        portfolio_size_buckets = {
            'zero_portfolios': 0,
            'one_portfolio': 0,
            'two_to_three_portfolios': 0,
            'four_plus_portfolios': 0,
        }

        rows = []
        for entry in user_totals.values():
            p_cnt = entry['portfolio_count']
            if p_cnt == 0:
                portfolio_size_buckets['zero_portfolios'] += 1
            elif p_cnt == 1:
                portfolio_size_buckets['one_portfolio'] += 1
            elif p_cnt <= 3:
                portfolio_size_buckets['two_to_three_portfolios'] += 1
            else:
                portfolio_size_buckets['four_plus_portfolios'] += 1

            tr: CompletenessTracker = entry['tracker']
            val = quantize_currency(tr.total_amount)
            is_incomplete = not tr.is_complete
            if tr.total_holdings_count == 0:
                tiers['no_holdings'] += 1
            elif is_incomplete:
                tiers['incomplete'] += 1
            elif val < Decimal('500000'):
                tiers['under_5L'] += 1
            elif val < Decimal('2500000'):
                tiers['5L_to_25L'] += 1
            elif val < Decimal('10000000'):
                tiers['25L_to_1Cr'] += 1
            else:
                tiers['1Cr_plus'] += 1

            if include_user_rows:
                rows.append({
                    'user_id': entry['user_id'],
                    'portfolio_count': entry['portfolio_count'],
                    'investment_count': tr.total_holdings_count,
                    'total_value': val,
                    'unconverted_count': tr.missing_fx_count,
                    'missing_valuation_count': tr.missing_valuation_count,
                    'unverified_valuation_count': tr.unverified_valuation_count,
                    'valuation_status': tr.valuation_status,
                    'email': entry['email'],
                    'full_name': entry['full_name'],
                    'is_demo': entry['is_demo'],
                    'date_joined': entry['date_joined'],
                })

        result: Dict[str, Any] = {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'as_of_date': eff_date.isoformat(),
            'reporting_currency': dst_curr,
            'user_count': len(users),
            'tier_distribution': tiers,
            'portfolio_size_distribution': portfolio_size_buckets,
        }
        if include_user_rows:
            rows.sort(key=lambda r: r['total_value'], reverse=True)
            result['users'] = rows
        return result

    @classmethod
    def get_market_data_sync_status(cls, *, include_instruments: bool = True) -> Dict[str, Any]:
        """Return scheduler job states and instrument coverage freshness summary without N+1 DB queries."""
        jobs = {}
        for job_name in MarketDataSchedulerService.JOBS:
            raw_state = dict(MarketDataSchedulerService.get_job_state(job_name))
            last_error = raw_state.pop('last_error', None)
            raw_state['has_error'] = bool(last_error)
            jobs[job_name] = raw_state

        now_utc = datetime.now(timezone.utc)
        instruments = list(
            Instrument.objects.using('default')
            .filter(is_active=True)
            .only('id', 'symbol', 'asset_class', 'currency')
        )
        inst_ids = [inst.id for inst in instruments]
        cov_map = {
            c.instrument_id: c
            for c in InstrumentCoverage.objects.using('market_data').filter(instrument_id__in=inst_ids)
        } if inst_ids else {}

        # Bulk-fetch latest PUBLISHED non-synthetic PriceObservation per instrument in ONE query on market_data.
        latest_obs_map: Dict[Any, Dict[str, Any]] = {}
        if inst_ids:
            md_conn = connections['market_data']
            if md_conn.vendor == 'postgresql':
                # Index-backed LATERAL top-1 probe avoids scanning & disk-sorting all observations.
                with md_conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT t.instrument_id, p.effective_at, p.source
                        FROM unnest(%s::uuid[]) AS t(instrument_id)
                        CROSS JOIN LATERAL (
                            SELECT effective_at, source
                            FROM price_observations
                            WHERE instrument_id = t.instrument_id
                              AND status = %s
                              AND is_synthetic = FALSE
                            ORDER BY effective_at DESC, id DESC
                            LIMIT 1
                        ) AS p
                        """,
                        [[str(iid) for iid in inst_ids], ObservationStatus.PUBLISHED],
                    )
                    for row_inst_id, row_eff_at, row_source in cursor.fetchall():
                        norm_id = row_inst_id if isinstance(row_inst_id, uuid.UUID) else uuid.UUID(str(row_inst_id))
                        latest_obs_map[norm_id] = {
                            'instrument_id': norm_id,
                            'effective_at': row_eff_at,
                            'source': row_source,
                        }
            else:
                obs_qs = (
                    PriceObservation.objects.using('market_data')
                    .filter(
                        instrument_id__in=inst_ids,
                        status=ObservationStatus.PUBLISHED,
                        is_synthetic=False,
                    )
                    .order_by('instrument_id', '-effective_at', '-id')
                )
                for row in obs_qs.values('instrument_id', 'effective_at', 'source').iterator(chunk_size=500):
                    if row['instrument_id'] not in latest_obs_map:
                        latest_obs_map[row['instrument_id']] = row

        fresh_count = 0
        stale_count = 0
        missing_count = 0
        future_dated_count = 0
        instrument_statuses = []

        for inst in instruments:
            cov = cov_map.get(inst.id)
            latest_obs = latest_obs_map.get(inst.id)
            freshness_hours = (
                cov.freshness_hours
                if cov
                else PriceResolver.DEFAULT_FRESHNESS_HOURS.get(inst.asset_class, 24)
            )
            if latest_obs is None:
                obs_status = 'MISSING'
                missing_count += 1
                age_hours = None
            else:
                eff_at = latest_obs['effective_at']
                if dj_timezone.is_naive(eff_at):
                    eff_at = dj_timezone.make_aware(eff_at, timezone.utc)
                delta_secs = (now_utc - eff_at).total_seconds()
                age_hours = round(delta_secs / 3600.0, 2)
                if delta_secs < 0:
                    obs_status = 'FUTURE_DATED'
                    future_dated_count += 1
                elif delta_secs <= freshness_hours * 3600.0:
                    obs_status = 'FRESH'
                    fresh_count += 1
                else:
                    obs_status = 'STALE'
                    stale_count += 1

            if include_instruments:
                instrument_statuses.append({
                    'instrument_id': str(inst.id),
                    'symbol': inst.symbol,
                    'asset_class': inst.asset_class,
                    'status': obs_status,
                    'latest_effective_at': latest_obs['effective_at'].isoformat() if latest_obs else None,
                    'latest_source': latest_obs['source'] if latest_obs else None,
                    'age_hours': age_hours,
                })

        payload: Dict[str, Any] = {
            'checked_at': now_utc.isoformat(),
            'scheduler_jobs': jobs,
            'coverage_summary': {
                'total_active_instruments': len(instruments),
                'fresh_count': fresh_count,
                'stale_count': stale_count,
                'missing_count': missing_count,
                'future_dated_count': future_dated_count,
            },
        }
        if include_instruments:
            payload['instruments'] = instrument_statuses
        return payload
