"""
Admin-grade analytics and monitoring queries with explicit separation between
genuine registered users and synthetic demo accounts.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from django.db.models import QuerySet
from django.utils import timezone as dj_timezone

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
from apps.users.models import User

MARKET_TZ = ZoneInfo('Asia/Kolkata')


class AdminAnalyticsService:
    """
    Aggregates platform-wide user, portfolio, AUM, allocation, growth, and
    market-data sync metrics with strict genuine vs. demo scoping.
    """

    MODE_GENUINE_ONLY = 'GENUINE_ONLY'
    MODE_DEMO_ONLY = 'DEMO_ONLY'
    MODE_COMBINED = 'COMBINED'
    VALID_MODES = {MODE_GENUINE_ONLY, MODE_DEMO_ONLY, MODE_COMBINED}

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
    ) -> Tuple[Optional[Decimal], str]:
        src_curr = (from_currency or to_currency or 'INR').upper().strip()
        dst_curr = (to_currency or 'INR').upper().strip()
        if src_curr == dst_curr:
            return to_decimal(amount), 'SAME_CURRENCY'
        converted, _, fx_status = FXConversionService.convert_amount(
            amount=to_decimal(amount),
            from_currency=src_curr,
            to_currency=dst_curr,
            as_of_date=eff_date,
            max_staleness_days=365,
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
        """Return user, portfolio, investment, and FX-normalized AUM summary."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        eff_date = as_of_date or dj_timezone.now().astimezone(MARKET_TZ).date()
        dst_curr = (reporting_currency or 'INR').upper().strip()

        users_qs = cls.get_scoped_users(mode)
        total_users = users_qs.count()
        genuine_users = users_qs.filter(is_demo=False).count()
        demo_users = users_qs.filter(is_demo=True).count()

        portfolios_qs = Portfolio.objects.using('default').filter(user__in=users_qs)
        investments_qs = Investment.objects.using('default').filter(
            user__in=users_qs,
            is_active=True,
        ).select_related('user', 'portfolio')

        total_aum = Decimal('0.00')
        unconverted_count = 0
        missing_fx_currencies = set()

        for inv in investments_qs.iterator(chunk_size=200):
            val = to_decimal(inv.current_value)
            converted, fx_status = cls._convert_to_reporting_currency(
                val, inv.currency, dst_curr, eff_date
            )
            if converted is None or fx_status == 'MISSING':
                unconverted_count += 1
                missing_fx_currencies.add(inv.currency)
                continue
            total_aum += converted

        return {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'as_of_date': eff_date.isoformat(),
            'reporting_currency': dst_curr,
            'total_users': total_users,
            'genuine_users': genuine_users,
            'demo_users': demo_users,
            'portfolio_count': portfolios_qs.count(),
            'active_investment_count': investments_qs.count(),
            'total_aum': quantize_currency(total_aum),
            'unconverted_holdings_count': unconverted_count,
            'missing_fx_currencies': sorted(missing_fx_currencies),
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
        dst_curr = (reporting_currency or 'INR').upper().strip()

        users_qs = cls.get_scoped_users(mode)
        investments = Investment.objects.using('default').filter(
            user__in=users_qs,
            is_active=True,
        ).select_related('user')

        cat_labels = dict(AssetCategory.choices)
        buckets: Dict[str, Dict[str, Any]] = {}
        grand_total = Decimal('0.00')
        unconverted_count = 0

        for inv in investments.iterator(chunk_size=200):
            converted, fx_status = cls._convert_to_reporting_currency(
                to_decimal(inv.current_value), inv.currency, dst_curr, eff_date
            )
            if converted is None or fx_status == 'MISSING':
                unconverted_count += 1
                continue

            key = inv.category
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
            buckets[key]['user_ids'].add(inv.user_id)
            grand_total += converted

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

        return {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'as_of_date': eff_date.isoformat(),
            'reporting_currency': dst_curr,
            'total_aum': quantize_currency(grand_total),
            'unconverted_holdings_count': unconverted_count,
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
        """Reconstruct FX-normalized aggregate AUM timeline across valuation dates."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        eff_end = end_date or dj_timezone.now().astimezone(MARKET_TZ).date()
        dst_curr = (reporting_currency or 'INR').upper().strip()

        users_qs = cls.get_scoped_users(mode)
        investments = list(
            Investment.objects.using('default')
            .filter(user__in=users_qs, is_active=True)
            .only('id', 'user_id', 'currency')
        )
        inv_map = {inv.id: inv for inv in investments}
        if not inv_map:
            return {
                'demo_mode': mode,
                'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
                'reporting_currency': dst_curr,
                'series': [],
            }

        val_qs = InvestmentValuation.objects.using('default').filter(
            investment_id__in=list(inv_map.keys()),
            valuation_date__lte=eff_end,
        ).order_by('valuation_date', 'created_at')
        if start_date:
            val_qs = val_qs.filter(valuation_date__gte=start_date)

        valuations = list(val_qs.values('investment_id', 'valuation_date', 'amount', 'currency'))
        all_dates = sorted({v['valuation_date'] for v in valuations})
        if not all_dates:
            return {
                'demo_mode': mode,
                'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
                'reporting_currency': dst_curr,
                'series': [],
            }

        # Group snapshots by date then carry forward latest known valuation per holding.
        by_date: Dict[date, List[Dict[str, Any]]] = {}
        for v in valuations:
            by_date.setdefault(v['valuation_date'], []).append(v)

        latest_per_holding: Dict[Any, Tuple[Decimal, str]] = {}
        series: List[Dict[str, Any]] = []

        for d in all_dates:
            for snap in by_date.get(d, []):
                latest_per_holding[snap['investment_id']] = (
                    to_decimal(snap['amount']),
                    snap['currency'],
                )

            total_val = Decimal('0.00')
            valued_users = set()
            unconverted = 0
            for inv_id, (amt, curr) in latest_per_holding.items():
                converted, fx_status = cls._convert_to_reporting_currency(amt, curr, dst_curr, d)
                if converted is None or fx_status == 'MISSING':
                    unconverted += 1
                    continue
                total_val += converted
                valued_users.add(inv_map[inv_id].user_id)

            series.append({
                'date': d.isoformat(),
                'total_aum': quantize_currency(total_val),
                'valued_holdings_count': len(latest_per_holding),
                'active_users_count': len(valued_users),
                'unconverted_holdings_count': unconverted,
            })

        return {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'reporting_currency': dst_curr,
            'series': series,
        }

    @classmethod
    def get_user_portfolio_distribution(
        cls,
        demo_mode: Optional[str] = None,
        include_demo: Optional[bool] = None,
        reporting_currency: str = 'INR',
        as_of_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """Compute per-user portfolio sizes and wealth-tier distribution buckets."""
        mode = cls.normalize_mode(demo_mode=demo_mode, include_demo=include_demo)
        eff_date = as_of_date or dj_timezone.now().astimezone(MARKET_TZ).date()
        dst_curr = (reporting_currency or 'INR').upper().strip()

        users = list(
            cls.get_scoped_users(mode).only('id', 'email', 'full_name', 'is_demo', 'date_joined')
        )
        portfolio_counts: Dict[Any, int] = {}
        for p in Portfolio.objects.using('default').filter(user__in=users).values('user_id'):
            uid = p['user_id']
            portfolio_counts[uid] = portfolio_counts.get(uid, 0) + 1

        user_totals: Dict[Any, Dict[str, Any]] = {
            u.id: {
                'user_id': str(u.id),
                'email': u.email,
                'full_name': u.full_name,
                'is_demo': u.is_demo,
                'date_joined': u.date_joined.isoformat() if u.date_joined else None,
                'portfolio_count': portfolio_counts.get(u.id, 0),
                'investment_count': 0,
                'total_value': Decimal('0.00'),
                'unconverted_count': 0,
            }
            for u in users
        }

        investments = Investment.objects.using('default').filter(
            user__in=users,
            is_active=True,
        ).only('id', 'user_id', 'current_value', 'currency')

        for inv in investments.iterator(chunk_size=200):
            entry = user_totals.get(inv.user_id)
            if entry is None:
                continue
            entry['investment_count'] += 1
            converted, fx_status = cls._convert_to_reporting_currency(
                to_decimal(inv.current_value), inv.currency, dst_curr, eff_date
            )
            if converted is None or fx_status == 'MISSING':
                entry['unconverted_count'] += 1
            else:
                entry['total_value'] += converted

        tiers = {
            'under_5L': 0,
            '5L_to_25L': 0,
            '25L_to_1Cr': 0,
            '1Cr_plus': 0,
        }
        rows = []
        for entry in user_totals.values():
            val = quantize_currency(entry['total_value'])
            entry['total_value'] = val
            rows.append(entry)
            if val < Decimal('500000'):
                tiers['under_5L'] += 1
            elif val < Decimal('2500000'):
                tiers['5L_to_25L'] += 1
            elif val < Decimal('10000000'):
                tiers['25L_to_1Cr'] += 1
            else:
                tiers['1Cr_plus'] += 1

        rows.sort(key=lambda r: r['total_value'], reverse=True)

        return {
            'demo_mode': mode,
            'includes_demo_data': mode in (cls.MODE_DEMO_ONLY, cls.MODE_COMBINED),
            'as_of_date': eff_date.isoformat(),
            'reporting_currency': dst_curr,
            'user_count': len(rows),
            'tier_distribution': tiers,
            'users': rows,
        }

    @classmethod
    def get_market_data_sync_status(cls) -> Dict[str, Any]:
        """Return scheduler job states and instrument coverage freshness summary."""
        jobs = {}
        for job_name in MarketDataSchedulerService.JOBS:
            jobs[job_name] = MarketDataSchedulerService.get_job_state(job_name)

        now_utc = datetime.now(timezone.utc)
        instruments = list(
            Instrument.objects.using('default')
            .filter(is_active=True)
            .only('id', 'symbol', 'asset_class', 'currency')
        )
        cov_map = {
            c.instrument_id: c
            for c in InstrumentCoverage.objects.using('market_data').all()
        }

        fresh_count = 0
        stale_count = 0
        missing_count = 0
        instrument_statuses = []

        for inst in instruments:
            cov = cov_map.get(inst.id)
            latest_obs = (
                PriceObservation.objects.using('market_data')
                .filter(
                    instrument_id=inst.id,
                    status=ObservationStatus.PUBLISHED,
                    is_synthetic=False,
                )
                .order_by('-effective_at')
                .first()
            )
            freshness_hours = (
                cov.freshness_hours
                if cov
                else PriceResolver.DEFAULT_FRESHNESS_HOURS.get(inst.asset_class, 24)
            )
            if latest_obs is None:
                status = 'MISSING'
                missing_count += 1
                age_hours = None
            else:
                eff_at = latest_obs.effective_at
                if dj_timezone.is_naive(eff_at):
                    eff_at = dj_timezone.make_aware(eff_at, timezone.utc)
                age_hours = round((now_utc - eff_at).total_seconds() / 3600.0, 2)
                if (now_utc - eff_at) <= timedelta(hours=freshness_hours):
                    status = 'FRESH'
                    fresh_count += 1
                else:
                    status = 'STALE'
                    stale_count += 1

            instrument_statuses.append({
                'instrument_id': str(inst.id),
                'symbol': inst.symbol,
                'asset_class': inst.asset_class,
                'status': status,
                'latest_effective_at': latest_obs.effective_at.isoformat() if latest_obs else None,
                'latest_source': latest_obs.source if latest_obs else None,
                'age_hours': age_hours,
            })

        return {
            'checked_at': now_utc.isoformat(),
            'scheduler_jobs': jobs,
            'coverage_summary': {
                'total_active_instruments': len(instruments),
                'fresh_count': fresh_count,
                'stale_count': stale_count,
                'missing_count': missing_count,
            },
            'instruments': instrument_statuses,
        }
