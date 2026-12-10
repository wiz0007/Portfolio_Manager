"""
Administrative user-management aggregation, inspection, and status-control service.
Uses the operational ('default') database with batch queries, FX-normalized totals,
and transactional session-invalidated status updates.
"""
import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import (
    Case,
    Count,
    DecimalField,
    F,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.admin_panel.models import MAX_AUDIT_REASON_LENGTH
from apps.admin_panel.services.asset_detail_mapper import extract_investment_details_and_date
from apps.admin_panel.services.audit_service import AdminAuditService, sanitize_text_value
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
from apps.analytics.services.financial_math import quantize_currency, to_decimal
from apps.analytics.services.fx_service import FXConversionService
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.portfolios.models.portfolio import SUPPORTED_CURRENCIES
from apps.users.models import User

MARKET_TZ = ZoneInfo('Asia/Kolkata')
REPORTING_CURRENCY = 'INR'
MAX_SEARCH_LENGTH = 120

ALLOWED_USER_ORDERINGS = {
    'full_name',
    '-full_name',
    'email',
    '-email',
    'date_joined',
    '-date_joined',
    'last_login',
    '-last_login',
    'last_activity_at',
    '-last_activity_at',
    'portfolio_count',
    '-portfolio_count',
    'investment_count',
    '-investment_count',
    'current_portfolio_value',
    '-current_portfolio_value',
}

ALLOWED_PORTFOLIO_ORDERINGS = {
    'created_at',
    '-created_at',
    'updated_at',
    '-updated_at',
    'name',
    '-name',
    'current_valuation',
    '-current_valuation',
}


def compute_account_duration_label(date_joined, as_of=None) -> str:
    """Compute human-readable account tenure dynamically without storing a DB column."""
    if not date_joined:
        return '0 days'
    now = as_of or timezone.now()
    delta_days = max((now.date() - date_joined.date()).days, 0)
    if delta_days == 0:
        return 'Today'
    if delta_days == 1:
        return '1 day'
    if delta_days < 30:
        return f'{delta_days} days'
    months = delta_days // 30
    if months < 12:
        return '1 month' if months == 1 else f'{months} months'
    years = months // 12
    rem_months = months % 12
    y_label = '1 year' if years == 1 else f'{years} years'
    if rem_months == 0:
        return y_label
    m_label = '1 month' if rem_months == 1 else f'{rem_months} months'
    return f'{y_label}, {m_label}'


class AdminUserManagementService:
    """Queries and mutates administrative views of user accounts safely."""

    @staticmethod
    def parse_uuid_or_raise(raw_id: str) -> uuid.UUID:
        try:
            return uuid.UUID(str(raw_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError({'id': 'Invalid UUID identifier.'}) from exc

    @staticmethod
    def _missing_valuation_q() -> Q:
        valued_sq = InvestmentValuation.objects.using('default').values('investment_id')
        return Q(current_value__isnull=True) | (
            Q(current_value=Decimal('0')) & ~Q(pk__in=Subquery(valued_sq))
        )

    @staticmethod
    def _get_snapshot_investment_ids(inv_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
        id_list = list(inv_ids)
        if not id_list:
            return set()
        return set(
            InvestmentValuation.objects.using('default')
            .filter(investment_id__in=id_list)
            .values_list('investment_id', flat=True)
            .distinct()
        )

    @staticmethod
    def classify_valuation_state(raw_val: Any, has_snapshot: bool) -> str:
        if raw_val is None:
            return 'MISSING_VALUATION'
        dec_val = to_decimal(raw_val)
        if dec_val == Decimal('0') and not has_snapshot:
            return 'MISSING_VALUATION'
        if not has_snapshot and dec_val > Decimal('0'):
            return 'UNVERIFIED'
        return 'VERIFIED'

    @classmethod
    def _build_fx_rate_cache(
        cls,
        currencies: Iterable[str],
        target_currency: str,
        eff_date: date,
    ) -> Dict[str, Tuple[Optional[Decimal], str]]:
        cache: Dict[str, Tuple[Optional[Decimal], str]] = {
            target_currency: (Decimal('1.000000'), 'SAME_CURRENCY')
        }
        for raw_c in currencies:
            curr = (raw_c or target_currency).upper().strip()
            if curr in cache:
                continue
            rate, fx_status = FXConversionService.get_rate(
                curr,
                target_currency,
                eff_date,
            )
            cache[curr] = (rate, fx_status)
        return cache

    @classmethod
    def _convert_cached(
        cls,
        amount: Optional[Decimal],
        from_currency: str,
        target_currency: str,
        fx_cache: Dict[str, Tuple[Optional[Decimal], str]],
        *,
        has_snapshot: bool = True,
    ) -> Tuple[Optional[Decimal], str]:
        val_state = cls.classify_valuation_state(amount, has_snapshot)
        if val_state == 'MISSING_VALUATION':
            return None, 'MISSING_VALUATION'
        curr = (from_currency or target_currency).upper().strip()
        rate, fx_status = fx_cache.get(curr, (None, 'MISSING'))
        if rate is None or fx_status == 'MISSING':
            return None, 'MISSING_FX'
        return to_decimal(amount) * rate, fx_status

    @staticmethod
    def validate_search_term(raw_search: Any) -> str:
        search = (raw_search or '').strip() if isinstance(raw_search, str) else ''
        if len(search) > MAX_SEARCH_LENGTH:
            raise ValidationError({'search': f'Search query cannot exceed {MAX_SEARCH_LENGTH} characters.'})
        return search

    @classmethod
    def build_filtered_user_queryset(cls, params: Dict[str, Any]) -> QuerySet[User]:
        portfolio_count_sq = Subquery(
            Portfolio.objects.using('default')
            .filter(user_id=OuterRef('pk'))
            .order_by()
            .values('user_id')
            .annotate(c=Count('id'))
            .values('c')[:1],
            output_field=IntegerField(),
        )
        investment_count_sq = Subquery(
            Investment.objects.using('default')
            .filter(user_id=OuterRef('pk'))
            .order_by()
            .values('user_id')
            .annotate(c=Count('id'))
            .values('c')[:1],
            output_field=IntegerField(),
        )
        qs = User.objects.using('default').annotate(
            portfolio_count=Coalesce(portfolio_count_sq, Value(0), output_field=IntegerField()),
            investment_count=Coalesce(investment_count_sq, Value(0), output_field=IntegerField()),
        )

        search = cls.validate_search_term(params.get('search'))
        if search:
            normalized_email_term = search.lower()
            qs = qs.filter(
                Q(full_name__icontains=search) | Q(email__icontains=normalized_email_term)
            )

        is_active = params.get('is_active')
        if is_active in ('true', 'True', '1', True):
            qs = qs.filter(is_active=True)
        elif is_active in ('false', 'False', '0', False):
            qs = qs.filter(is_active=False)

        is_verified = params.get('is_verified')
        if is_verified in ('true', 'True', '1', True):
            qs = qs.filter(email_verified_at__isnull=False)
        elif is_verified in ('false', 'False', '0', False):
            qs = qs.filter(email_verified_at__isnull=True)

        is_demo = params.get('is_demo')
        if is_demo in ('true', 'True', '1', True):
            qs = qs.filter(is_demo=True)
        elif is_demo in ('false', 'False', '0', False):
            qs = qs.filter(is_demo=False)

        parsed_dates: Dict[str, date] = {}
        for field_key, lookup in (
            ('joined_after', 'date_joined__date__gte'),
            ('joined_before', 'date_joined__date__lte'),
            ('active_after', 'last_activity_at__date__gte'),
            ('active_before', 'last_activity_at__date__lte'),
        ):
            raw_date = (params.get(field_key) or '').strip() if isinstance(params.get(field_key), str) else params.get(field_key)
            if raw_date:
                try:
                    parsed = date.fromisoformat(str(raw_date))
                except ValueError as exc:
                    raise ValidationError({field_key: 'Invalid date format. Use YYYY-MM-DD.'}) from exc
                parsed_dates[field_key] = parsed
                qs = qs.filter(**{lookup: parsed})

        if parsed_dates.get('joined_after') and parsed_dates.get('joined_before'):
            if parsed_dates['joined_after'] > parsed_dates['joined_before']:
                raise ValidationError({'joined_after': 'joined_after cannot be after joined_before.'})
        if parsed_dates.get('active_after') and parsed_dates.get('active_before'):
            if parsed_dates['active_after'] > parsed_dates['active_before']:
                raise ValidationError({'active_after': 'active_after cannot be after active_before.'})

        parsed_ints: Dict[str, int] = {}
        for int_key, lookup in (
            ('min_portfolios', 'portfolio_count__gte'),
            ('max_portfolios', 'portfolio_count__lte'),
            ('min_investments', 'investment_count__gte'),
            ('max_investments', 'investment_count__lte'),
        ):
            raw_int = params.get(int_key)
            if raw_int not in (None, ''):
                try:
                    val = int(raw_int)
                except (ValueError, TypeError) as exc:
                    raise ValidationError({int_key: 'Must be a valid integer.'}) from exc
                if val < 0:
                    raise ValidationError({int_key: 'Filter count must be non-negative.'})
                parsed_ints[int_key] = val
                qs = qs.filter(**{lookup: val})

        if 'min_portfolios' in parsed_ints and 'max_portfolios' in parsed_ints:
            if parsed_ints['min_portfolios'] > parsed_ints['max_portfolios']:
                raise ValidationError({'min_portfolios': 'min_portfolios cannot exceed max_portfolios.'})
        if 'min_investments' in parsed_ints and 'max_investments' in parsed_ints:
            if parsed_ints['min_investments'] > parsed_ints['max_investments']:
                raise ValidationError({'min_investments': 'min_investments cannot exceed max_investments.'})

        return qs

    @classmethod
    def get_ordered_users(cls, qs: QuerySet[User], ordering: Optional[str]) -> QuerySet[User]:
        order_key = (ordering or '-date_joined').strip()
        if order_key not in ALLOWED_USER_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported ordering field '{order_key}'."})

        if order_key in ('current_portfolio_value', '-current_portfolio_value'):
            eff_date = timezone.now().astimezone(MARKET_TZ).date()
            missing_val_q = cls._missing_valuation_q()
            active_invs = Investment.objects.using('default').filter(is_active=True)
            currencies = list(
                active_invs.exclude(missing_val_q)
                .values_list('currency', flat=True)
                .distinct()
            )
            fx_cache = cls._build_fx_rate_cache(currencies, REPORTING_CURRENCY, eff_date)
            whens = []
            missing_currencies = []
            for raw_curr in currencies:
                norm_curr = (raw_curr or REPORTING_CURRENCY).upper().strip()
                rate, fx_status = fx_cache.get(norm_curr, (None, 'MISSING'))
                if rate is not None and fx_status != 'MISSING':
                    whens.append(
                        When(
                            currency=raw_curr,
                            then=F('current_value') * Value(rate, output_field=DecimalField(max_digits=20, decimal_places=6)),
                        )
                    )
                else:
                    missing_currencies.append(raw_curr)

            if whens:
                converted_expr = Case(
                    *whens,
                    default=Value(Decimal('0.00'), output_field=DecimalField(max_digits=20, decimal_places=4)),
                    output_field=DecimalField(max_digits=20, decimal_places=4),
                )
                value_sq = Subquery(
                    active_invs.filter(user_id=OuterRef('pk'))
                    .exclude(missing_val_q)
                    .order_by()
                    .values('user_id')
                    .annotate(total=Sum(converted_expr))
                    .values('total')[:1],
                    output_field=DecimalField(max_digits=20, decimal_places=4),
                )
                qs = qs.annotate(
                    computed_portfolio_value=Coalesce(
                        value_sq,
                        Value(Decimal('0.00'), output_field=DecimalField(max_digits=20, decimal_places=4)),
                        output_field=DecimalField(max_digits=20, decimal_places=4),
                    )
                )
            else:
                qs = qs.annotate(
                    computed_portfolio_value=Value(
                        Decimal('0.00'),
                        output_field=DecimalField(max_digits=20, decimal_places=4),
                    )
                )

            missing_val_uids = active_invs.filter(missing_val_q).values('user_id')
            if missing_currencies:
                missing_fx_uids = (
                    active_invs.exclude(missing_val_q)
                    .filter(currency__in=missing_currencies)
                    .values('user_id')
                )
                qs = qs.annotate(
                    sort_completeness_bucket=Case(
                        When(pk__in=Subquery(missing_fx_uids), then=Value(2)),
                        When(pk__in=Subquery(missing_val_uids), then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                )
            else:
                qs = qs.annotate(
                    sort_completeness_bucket=Case(
                        When(pk__in=Subquery(missing_val_uids), then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                )

            sql_order = '-computed_portfolio_value' if order_key.startswith('-') else 'computed_portfolio_value'
            return qs.order_by('sort_completeness_bucket', sql_order, 'id')

        return qs.order_by(order_key, 'id')

    @classmethod
    def aggregate_user_financials(
        cls,
        user_ids: Iterable[uuid.UUID],
        reporting_currency: str = REPORTING_CURRENCY,
    ) -> Dict[uuid.UUID, Dict[str, Any]]:
        id_list = list(user_ids)
        if not id_list:
            return {}

        eff_date = timezone.now().astimezone(MARKET_TZ).date()
        portfolio_counts: Dict[uuid.UUID, int] = {
            row['user_id']: row['c']
            for row in Portfolio.objects.using('default')
            .filter(user_id__in=id_list)
            .values('user_id')
            .annotate(c=Count('id'))
        }

        investments = list(
            Investment.objects.using('default')
            .filter(user_id__in=id_list)
            .values('id', 'user_id', 'category', 'currency', 'is_active', 'current_value')
        )
        snapshot_inv_ids = cls._get_snapshot_investment_ids(inv['id'] for inv in investments)
        fx_cache = cls._build_fx_rate_cache(
            (inv['currency'] for inv in investments),
            reporting_currency,
            eff_date,
        )

        stats: Dict[uuid.UUID, Dict[str, Any]] = {
            uid: {
                'portfolio_count': portfolio_counts.get(uid, 0),
                'investment_count': 0,
                'active_investment_count': 0,
                'closed_investment_count': 0,
                'current_portfolio_value': Decimal('0.00'),
                'closed_portfolio_value': Decimal('0.00'),
                'base_currency': reporting_currency,
                'unconverted_holdings_count': 0,
                'missing_valuation_count': 0,
                'unverified_valuation_count': 0,
                'stale_fx_holdings_count': 0,
                'missing_fx_currencies': set(),
                'stale_fx_currencies': set(),
                'category_totals': {},
            }
            for uid in id_list
        }

        for inv in investments:
            entry = stats[inv['user_id']]
            entry['investment_count'] += 1
            has_snap = inv['id'] in snapshot_inv_ids
            val_state = cls.classify_valuation_state(inv['current_value'], has_snap)

            if not inv['is_active']:
                entry['closed_investment_count'] += 1
                if val_state != 'MISSING_VALUATION':
                    c_conv, c_fx = cls._convert_cached(
                        inv['current_value'],
                        inv['currency'],
                        reporting_currency,
                        fx_cache,
                        has_snapshot=has_snap,
                    )
                    if c_conv is not None and c_fx != 'MISSING_FX':
                        entry['closed_portfolio_value'] += c_conv
                continue

            entry['active_investment_count'] += 1
            if val_state == 'UNVERIFIED':
                entry['unverified_valuation_count'] += 1

            converted, fx_status = cls._convert_cached(
                inv['current_value'],
                inv['currency'],
                reporting_currency,
                fx_cache,
                has_snapshot=has_snap,
            )
            if fx_status == 'MISSING_VALUATION':
                entry['missing_valuation_count'] += 1
                continue
            if fx_status == 'MISSING_FX' or converted is None:
                entry['unconverted_holdings_count'] += 1
                entry['missing_fx_currencies'].add(inv['currency'])
                continue
            if fx_status == 'STALE':
                entry['stale_fx_holdings_count'] += 1
                entry['stale_fx_currencies'].add(inv['currency'])

            entry['current_portfolio_value'] += converted
            cat = inv['category']
            entry['category_totals'][cat] = entry['category_totals'].get(cat, Decimal('0.00')) + converted

        for entry in stats.values():
            entry['current_portfolio_value'] = quantize_currency(entry['current_portfolio_value'])
            entry['closed_portfolio_value'] = quantize_currency(entry['closed_portfolio_value'])
            entry['missing_fx_currencies'] = sorted(entry['missing_fx_currencies'])
            entry['stale_fx_currencies'] = sorted(entry['stale_fx_currencies'])
            if entry['unconverted_holdings_count'] > 0:
                entry['fx_freshness_status'] = 'MISSING'
            elif entry['stale_fx_holdings_count'] > 0:
                entry['fx_freshness_status'] = 'STALE'
            elif entry['active_investment_count'] == 0:
                entry['fx_freshness_status'] = 'NOT_APPLICABLE'
            else:
                entry['fx_freshness_status'] = 'EXACT'

            if entry['active_investment_count'] == 0:
                entry['valuation_status'] = 'NO_HOLDINGS'
            elif entry['unconverted_holdings_count'] > 0:
                entry['valuation_status'] = 'PARTIAL_FX'
            elif entry['missing_valuation_count'] > 0:
                entry['valuation_status'] = 'PARTIAL_VALUATION'
            else:
                entry['valuation_status'] = 'COMPLETE'

        return stats

    @classmethod
    def get_user_detail_payload(cls, user: User) -> Dict[str, Any]:
        summary = cls.aggregate_user_financials([user.id]).get(user.id, {})
        cat_labels = dict(AssetCategory.choices)
        grand_total = summary.get('current_portfolio_value', Decimal('0.00'))
        cat_dist = []
        for key, val in sorted(
            summary.get('category_totals', {}).items(),
            key=lambda kv: kv[1],
            reverse=True,
        ):
            pct = (
                ((val / grand_total) * Decimal('100')).quantize(Decimal('0.01'))
                if grand_total > 0
                else Decimal('0.00')
            )
            cat_dist.append({
                'category': key,
                'label': cat_labels.get(key, key.replace('_', ' ').title()),
                'market_value': str(quantize_currency(val)),
                'percentage': str(pct),
            })

        return {
            'id': str(user.id),
            'full_name': user.full_name,
            'email': user.email,
            'date_joined': user.date_joined,
            'account_duration': compute_account_duration_label(user.date_joined),
            'last_login': user.last_login,
            'last_activity_at': user.last_activity_at,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'is_demo': user.is_demo,
            'email_verified_at': user.email_verified_at,
            'is_email_verified': user.is_email_verified,
            'portfolio_summary': {
                'total_portfolios': summary.get('portfolio_count', 0),
                'total_investments': summary.get('investment_count', 0),
                'active_investments': summary.get('active_investment_count', 0),
                'closed_investments': summary.get('closed_investment_count', 0),
                'aggregate_current_value': str(grand_total),
                'reporting_currency': summary.get('base_currency', REPORTING_CURRENCY),
                'valuation_status': summary.get('valuation_status', 'NO_HOLDINGS'),
                'unconverted_holdings_count': summary.get('unconverted_holdings_count', 0),
                'missing_fx_currencies': summary.get('missing_fx_currencies', []),
                'stale_fx_holdings_count': summary.get('stale_fx_holdings_count', 0),
                'stale_fx_currencies': summary.get('stale_fx_currencies', []),
                'fx_freshness_status': summary.get('fx_freshness_status', 'NOT_APPLICABLE'),
                'missing_valuation_count': summary.get('missing_valuation_count', 0),
                'unverified_valuation_count': summary.get('unverified_valuation_count', 0),
            },
            'category_distribution': cat_dist,
        }

    @classmethod
    def build_portfolio_reporting_valuation_annotations(
        cls,
        portfolio_qs: QuerySet[Portfolio],
        *,
        eff_date: Optional[date] = None,
    ) -> QuerySet[Portfolio]:
        """
        Annotate a Portfolio queryset with globally comparable active valuation in
        `REPORTING_CURRENCY` (`computed_valuation`) and `sort_missing_fx` (1 if any active
        non-null holding lacks an FX rate to REPORTING_CURRENCY, else 0).
        Portfolios with incomplete FX conversion sort deterministically last.
        """
        check_date = eff_date or timezone.now().astimezone(MARKET_TZ).date()
        missing_val_q = cls._missing_valuation_q()
        active_invs = Investment.objects.using('default').filter(
            portfolio_id__in=portfolio_qs.order_by().values('id'),
            is_active=True,
        )
        currencies = list(
            active_invs.exclude(missing_val_q)
            .values_list('currency', flat=True)
            .distinct()
        )
        fx_cache = cls._build_fx_rate_cache(currencies, REPORTING_CURRENCY, check_date)

        whens = []
        missing_currencies = []
        for raw_curr in currencies:
            norm_curr = (raw_curr or REPORTING_CURRENCY).upper().strip()
            rate, fx_status = fx_cache.get(norm_curr, (None, 'MISSING'))
            if rate is not None and fx_status != 'MISSING':
                whens.append(
                    When(
                        currency=raw_curr,
                        then=F('current_value') * Value(
                            rate, output_field=DecimalField(max_digits=20, decimal_places=6)
                        ),
                    )
                )
            else:
                missing_currencies.append(raw_curr)

        if whens:
            converted_expr = Case(
                *whens,
                default=Value(Decimal('0.00'), output_field=DecimalField(max_digits=20, decimal_places=4)),
                output_field=DecimalField(max_digits=20, decimal_places=4),
            )
            val_sq = Subquery(
                Investment.objects.using('default')
                .filter(portfolio_id=OuterRef('pk'), is_active=True)
                .exclude(missing_val_q)
                .order_by()
                .values('portfolio_id')
                .annotate(total=Sum(converted_expr))
                .values('total')[:1],
                output_field=DecimalField(max_digits=20, decimal_places=4),
            )
            annotated = portfolio_qs.annotate(
                computed_valuation=Coalesce(
                    val_sq,
                    Value(Decimal('0.00'), output_field=DecimalField(max_digits=20, decimal_places=4)),
                    output_field=DecimalField(max_digits=20, decimal_places=4),
                )
            )
        else:
            annotated = portfolio_qs.annotate(
                computed_valuation=Value(
                    Decimal('0.00'),
                    output_field=DecimalField(max_digits=20, decimal_places=4),
                )
            )

        missing_val_pids = (
            Investment.objects.using('default')
            .filter(is_active=True)
            .filter(missing_val_q)
            .values('portfolio_id')
        )
        if missing_currencies:
            missing_fx_pids = (
                Investment.objects.using('default')
                .filter(is_active=True, currency__in=missing_currencies)
                .exclude(missing_val_q)
                .values('portfolio_id')
            )
            annotated = annotated.annotate(
                sort_completeness_bucket=Case(
                    When(pk__in=Subquery(missing_fx_pids), then=Value(2)),
                    When(pk__in=Subquery(missing_val_pids), then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                )
            )
        else:
            annotated = annotated.annotate(
                sort_completeness_bucket=Case(
                    When(pk__in=Subquery(missing_val_pids), then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                )
            )

        return annotated

    @classmethod
    def get_user_portfolios_queryset(cls, user: User, params: Dict[str, Any]) -> QuerySet[Portfolio]:
        qs = Portfolio.objects.using('default').filter(user=user)
        search = cls.validate_search_term(params.get('search'))
        if search:
            qs = qs.filter(name__icontains=search)

        currency = (params.get('currency') or params.get('base_currency') or '').strip().upper()
        if currency:
            if currency not in SUPPORTED_CURRENCIES:
                raise ValidationError({'currency': f"Unsupported currency '{currency}'."})
            qs = qs.filter(base_currency=currency)

        ordering = (params.get('ordering') or '-created_at').strip()
        if ordering not in ALLOWED_PORTFOLIO_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported portfolio ordering field '{ordering}'."})

        if ordering in ('current_valuation', '-current_valuation'):
            qs = cls.build_portfolio_reporting_valuation_annotations(qs)
            sql_order = '-computed_valuation' if ordering.startswith('-') else 'computed_valuation'
            return qs.order_by('sort_completeness_bucket', sql_order, 'id')

        return qs.order_by(ordering, 'id')

    @classmethod
    def serialize_portfolio_page(cls, portfolios: Iterable[Portfolio]) -> List[Dict[str, Any]]:
        portfolio_list = list(portfolios)
        if not portfolio_list:
            return []

        eff_date = timezone.now().astimezone(MARKET_TZ).date()
        portfolio_by_id = {p.id: p for p in portfolio_list}
        inv_rows = list(
            Investment.objects.using('default')
            .filter(portfolio_id__in=list(portfolio_by_id.keys()))
            .values('id', 'portfolio_id', 'currency', 'is_active', 'current_value')
        )
        snapshot_inv_ids = cls._get_snapshot_investment_ids(inv['id'] for inv in inv_rows)
        fx_cache = cls._build_fx_rate_cache(
            {*(inv['currency'] for inv in inv_rows), *(p.base_currency for p in portfolio_list)},
            REPORTING_CURRENCY,
            eff_date,
        )

        by_pid: Dict[uuid.UUID, Dict[str, Any]] = {
            p.id: {
                'total': 0,
                'active': 0,
                'closed': 0,
                'val': Decimal('0.00'),
                'closed_val': Decimal('0.00'),
                'unconverted': 0,
                'missing_valuation': 0,
                'unverified_valuation': 0,
                'stale_fx': 0,
                'reporting_val': Decimal('0.00'),
                'reporting_unconverted': 0,
            }
            for p in portfolio_list
        }

        pair_cache: Dict[Tuple[str, str], Tuple[Optional[Decimal], str]] = {}
        for inv in inv_rows:
            stat = by_pid[inv['portfolio_id']]
            stat['total'] += 1
            has_snap = inv['id'] in snapshot_inv_ids
            val_state = cls.classify_valuation_state(inv['current_value'], has_snap)
            p_obj = portfolio_by_id[inv['portfolio_id']]
            dst = p_obj.base_currency
            src = (inv['currency'] or dst).upper()

            if not inv['is_active']:
                stat['closed'] += 1
                if val_state != 'MISSING_VALUATION':
                    if src == dst:
                        stat['closed_val'] += to_decimal(inv['current_value'])
                    else:
                        if (src, dst) not in pair_cache:
                            pair_cache[(src, dst)] = FXConversionService.get_rate(src, dst, eff_date)
                        r_c, st_c = pair_cache[(src, dst)]
                        if r_c is not None and st_c != 'MISSING':
                            stat['closed_val'] += to_decimal(inv['current_value']) * r_c
                continue

            stat['active'] += 1
            if val_state == 'UNVERIFIED':
                stat['unverified_valuation'] += 1

            rep_conv, rep_st = cls._convert_cached(
                inv['current_value'], src, REPORTING_CURRENCY, fx_cache, has_snapshot=has_snap
            )
            if rep_st == 'MISSING_VALUATION':
                stat['missing_valuation'] += 1
                continue
            if rep_conv is None or rep_st == 'MISSING_FX':
                stat['reporting_unconverted'] += 1
            else:
                stat['reporting_val'] += rep_conv

            if src == dst:
                stat['val'] += to_decimal(inv['current_value'])
            elif dst == REPORTING_CURRENCY:
                if rep_conv is None:
                    stat['unconverted'] += 1
                else:
                    if rep_st == 'STALE':
                        stat['stale_fx'] += 1
                    stat['val'] += rep_conv
            else:
                key = (src, dst)
                if key not in pair_cache:
                    pair_cache[key] = FXConversionService.get_rate(src, dst, eff_date)
                r, st = pair_cache[key]
                if r is None or st == 'MISSING':
                    stat['unconverted'] += 1
                else:
                    if st == 'STALE':
                        stat['stale_fx'] += 1
                    stat['val'] += to_decimal(inv['current_value']) * r

        rows = []
        for p in portfolio_list:
            st = by_pid[p.id]
            active_val = quantize_currency(st['val'])
            closed_val = quantize_currency(st['closed_val'])
            if st['active'] == 0:
                val_status = 'NO_HOLDINGS'
            elif st['unconverted'] > 0:
                val_status = 'PARTIAL_FX'
            elif st['missing_valuation'] > 0:
                val_status = 'PARTIAL_VALUATION'
            else:
                val_status = 'COMPLETE'
            rows.append({
                'id': str(p.id),
                'name': p.name,
                'description': p.description,
                'base_currency': p.base_currency,
                'is_archived': p.is_archived,
                'created_at': p.created_at,
                'updated_at': p.updated_at,
                'total_investment_count': st['total'],
                'active_investment_count': st['active'],
                'closed_investment_count': st['closed'],
                'current_valuation': str(active_val),
                'active_valuation': str(active_val),
                'closed_valuation': str(closed_val),
                'total_recorded_valuation': str(quantize_currency(active_val + closed_val)),
                'valuation_status': val_status,
                'unconverted_holdings_count': st['unconverted'],
                'missing_valuation_count': st['missing_valuation'],
                'unverified_valuation_count': st['unverified_valuation'],
                'stale_fx_holdings_count': st['stale_fx'],
                'reporting_currency': REPORTING_CURRENCY,
                'reporting_valuation': (
                    None
                    if st['reporting_unconverted'] > 0 or st['missing_valuation'] > 0
                    else str(quantize_currency(st['reporting_val']))
                ),
                'reporting_unconverted_holdings_count': st['reporting_unconverted'],
            })
        return rows

    @classmethod
    def get_user_portfolios(cls, user: User, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        qs = cls.get_user_portfolios_queryset(user, params)
        return cls.serialize_portfolio_page(list(qs))

    @staticmethod
    def extract_investment_details(inv: Investment) -> Tuple[Optional[date], Dict[str, Any]]:
        """Extract actual acquisition date and masked category-specific detail fields safely."""
        return extract_investment_details_and_date(inv)

    @classmethod
    def invalidate_user_sessions(cls, user_id: uuid.UUID, *, max_scan: int = 2000) -> int:
        """
        Sweep non-expired DB sessions belonging to `user_id` in bounded chunks.
        Primary cryptographic revocation occurs atomically via `User.session_version`
        inside `update_user_status`; bounded scanning avoids full-table O(N) locks on
        large session tables (use `cleanup_inactive_sessions` command for full purges).
        """
        target_str = str(user_id)
        now = timezone.now()
        deleted_total = 0
        batch_keys: List[str] = []
        session_qs = (
            Session.objects.using('default')
            .filter(expire_date__gte=now)
            .order_by('-expire_date')
            .only('session_key', 'session_data')[:max_scan]
        )
        for sess in session_qs.iterator(chunk_size=200):
            try:
                decoded = sess.get_decoded()
                if str(decoded.get('_auth_user_id', '')) == target_str:
                    batch_keys.append(sess.session_key)
                    if len(batch_keys) >= 200:
                        deleted_count, _ = Session.objects.using('default').filter(
                            session_key__in=batch_keys
                        ).delete()
                        deleted_total += deleted_count
                        batch_keys.clear()
            except Exception:
                continue
        if batch_keys:
            deleted_count, _ = Session.objects.using('default').filter(
                session_key__in=batch_keys
            ).delete()
            deleted_total += deleted_count
        return deleted_total

    @classmethod
    def update_user_status(
        cls,
        *,
        actor: User,
        target_user_id: uuid.UUID,
        is_active: bool,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Transactionally update `User.is_active`, enforce self-deactivation and last-active
        superuser guards under deterministic row locks, increment `session_version` monotonically
        on deactivation, persist mandatory AdminAuditLog, and purge stored DB sessions.
        """
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        if not clean_reason:
            raise ValidationError({'reason': 'A valid administrative reason is required.'})

        if str(actor.id) == str(target_user_id) and not is_active:
            raise ValidationError({'is_active': 'Administrators cannot deactivate their own account.'})

        with transaction.atomic(using='default'):
            # Acquire one unified sorted lock set over {actor, target} plus all active superusers
            # so competing multi-superuser transitions never acquire user rows out of order.
            locked_users = {
                u.id: u
                for u in User.objects.using('default')
                .filter(Q(pk__in={actor.id, target_user_id}) | Q(is_active=True, is_superuser=True))
                .order_by('id')
                .select_for_update()
            }
            locked_actor = locked_users.get(actor.id)
            target = locked_users.get(target_user_id)

            AdminAuthorizationService.require_authorized_admin(locked_actor)

            if target is None:
                raise LookupError('User not found.')

            if target.is_superuser or target.is_staff:
                AdminAuthorizationService.require_authorized_superuser(locked_actor)
                if target.is_superuser and not is_active and target.is_active:
                    remaining_superusers = [
                        uid
                        for uid, u in locked_users.items()
                        if u.is_active and u.is_superuser and uid != target.id
                    ]
                    if not remaining_superusers:
                        raise ValidationError(
                            {'is_active': 'Cannot deactivate the last remaining active superuser.'}
                        )

            if target.is_active == is_active:
                return {
                    'id': str(target.id),
                    'email': target.email,
                    'is_active': target.is_active,
                    'changed': False,
                    'sessions_invalidated': 0,
                    'message': 'Account status is already in the requested state.',
                }

            previous_status = target.is_active
            target.is_active = is_active
            update_fields = ['is_active', 'updated_at']
            if not is_active:
                target.session_version = (target.session_version or 0) + 1
                update_fields.append('session_version')
            target.save(using='default', update_fields=update_fields)

            action = 'USER_ACTIVATED' if is_active else 'USER_DEACTIVATED'
            audit_entry = AdminAuditService.log_action(
                actor=locked_actor,
                action=action,
                target_type='User',
                target_id=str(target.id),
                changes={
                    'is_active': {
                        'before': previous_status,
                        'after': is_active,
                    }
                },
                reason=clean_reason,
            )

        sessions_invalidated = 0
        if not is_active:
            sessions_invalidated = cls.invalidate_user_sessions(target.id)

        return {
            'id': str(target.id),
            'email': target.email,
            'is_active': target.is_active,
            'changed': True,
            'audit_id': str(audit_entry.id),
            'sessions_invalidated': sessions_invalidated,
            'message': f"User account {'activated' if is_active else 'deactivated'} successfully.",
        }
