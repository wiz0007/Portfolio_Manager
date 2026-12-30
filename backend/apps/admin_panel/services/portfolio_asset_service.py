"""
Administrative portfolio & asset management service (Sprint 3).

Provides DB-paginated, globally SQL-sorted portfolio & investment queries,
FX-normalized summaries with unconverted currency disclosure, normalized
acquisition-date resolution, audited portfolio archival/restoration, and
atomic investment lifecycle & visibility operations.
"""
import logging
import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction
from django.db.models import (
    Case,
    Count,
    DateField,
    DecimalField,
    F,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.admin_panel.models import MAX_AUDIT_REASON_LENGTH
from apps.admin_panel.services.activity_log_service import (
    parse_bool_flag,
    parse_date_filter,
)
from apps.admin_panel.services.asset_detail_mapper import (
    extract_investment_details_and_date,
    resolve_acquisition_date,
)
from apps.admin_panel.services.audit_service import AdminAuditService, sanitize_text_value
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
from apps.admin_panel.services.user_management_service import (
    MARKET_TZ,
    REPORTING_CURRENCY,
    AdminUserManagementService,
)
from apps.analytics.services.financial_completeness import (
    CompletenessTracker,
    FinancialCompletenessService,
)
from apps.analytics.services.financial_math import quantize_currency, to_decimal
from apps.analytics.services.fx_service import FXConversionService
from apps.assets.models.investment import AssetCategory, Investment, ValuationMethod
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.portfolios.models.portfolio import SUPPORTED_CURRENCIES
from apps.users.models import User

logger = logging.getLogger(__name__)

ALLOWED_ADMIN_PORTFOLIO_ORDERINGS = {
    'created_at',
    '-created_at',
    'updated_at',
    '-updated_at',
    'name',
    '-name',
    'current_valuation',
    '-current_valuation',
    'investment_count',
    '-investment_count',
}

ALLOWED_ADMIN_INVESTMENT_ORDERINGS = {
    'created_at',
    '-created_at',
    'updated_at',
    '-updated_at',
    'current_value',
    '-current_value',
    'acquisition_date',
    '-acquisition_date',
}


def _parse_bool_param(raw: Any, field_name: str, true_aliases=('true', '1', 'active', 'visible'), false_aliases=('false', '0', 'closed', 'hidden', 'archived')) -> Optional[bool]:
    if raw is None or raw == '':
        return None
    if isinstance(raw, bool):
        return raw
    norm = str(raw).strip().lower()
    if norm in true_aliases:
        return True
    if norm in false_aliases:
        return False
    raise ValidationError({field_name: f"Invalid filter value '{raw}'."})


class AdminPortfolioAssetService:
    """Queries and mutates administrative portfolio & investment views safely."""

    HISTORY_PREVIEW_LIMIT = 50

    @classmethod
    def _annotate_investment_reporting_value(cls, inv_qs: QuerySet[Investment]) -> QuerySet[Investment]:
        """
        Annotate investments with `effective_reporting_value` normalized into REPORTING_CURRENCY.
        Investments with missing valuation (`current_value is None` or `0` without any snapshot)
        or missing/expired FX rate receive NULL so global sorting always orders incomplete items last.
        """
        eff_date = timezone.now().astimezone(MARKET_TZ).date()
        missing_val_q = AdminUserManagementService._missing_valuation_q()
        currencies = list(
            inv_qs.order_by()
            .exclude(missing_val_q)
            .values_list('currency', flat=True)
            .distinct()
        )
        fx_cache = AdminUserManagementService._build_fx_rate_cache(
            currencies, REPORTING_CURRENCY, eff_date
        )
        valued_sq = InvestmentValuation.objects.using('default').values('investment_id')
        whens = []
        for raw_curr in currencies:
            norm_curr = (raw_curr or REPORTING_CURRENCY).upper().strip()
            rate, fx_status = fx_cache.get(norm_curr, (None, 'MISSING'))
            if rate is not None and fx_status != 'MISSING':
                whens.append(
                    When(
                        Q(currency=raw_curr) & Q(current_value__isnull=False)
                        & (Q(current_value__gt=0) | Q(pk__in=Subquery(valued_sq))),
                        then=F('current_value') * Value(
                            rate, output_field=DecimalField(max_digits=20, decimal_places=6)
                        ),
                    )
                )

        return inv_qs.annotate(
            effective_reporting_value=Case(
                *whens,
                default=Value(None),
                output_field=DecimalField(max_digits=20, decimal_places=4),
            )
        )

    @classmethod
    def _annotate_portfolio_counts(cls, qs: QuerySet[Portfolio]) -> QuerySet[Portfolio]:
        total_sq = Subquery(
            Investment.objects.using('default')
            .filter(portfolio_id=OuterRef('pk'))
            .order_by()
            .values('portfolio_id')
            .annotate(c=Count('id'))
            .values('c')[:1],
            output_field=IntegerField(),
        )
        active_sq = Subquery(
            Investment.objects.using('default')
            .filter(portfolio_id=OuterRef('pk'), is_active=True)
            .order_by()
            .values('portfolio_id')
            .annotate(c=Count('id'))
            .values('c')[:1],
            output_field=IntegerField(),
        )
        closed_sq = Subquery(
            Investment.objects.using('default')
            .filter(portfolio_id=OuterRef('pk'), is_active=False)
            .order_by()
            .values('portfolio_id')
            .annotate(c=Count('id'))
            .values('c')[:1],
            output_field=IntegerField(),
        )
        hidden_sq = Subquery(
            Investment.objects.using('default')
            .filter(portfolio_id=OuterRef('pk'), is_visible=False)
            .order_by()
            .values('portfolio_id')
            .annotate(c=Count('id'))
            .values('c')[:1],
            output_field=IntegerField(),
        )
        return qs.annotate(
            total_investment_count=Coalesce(total_sq, Value(0), output_field=IntegerField()),
            active_investment_count=Coalesce(active_sq, Value(0), output_field=IntegerField()),
            closed_investment_count=Coalesce(closed_sq, Value(0), output_field=IntegerField()),
            hidden_investment_count=Coalesce(hidden_sq, Value(0), output_field=IntegerField()),
        )

    @classmethod
    def get_portfolios_queryset(cls, params: Dict[str, Any]) -> QuerySet[Portfolio]:
        qs = Portfolio.objects.using('default').select_related('user')

        search = AdminUserManagementService.validate_search_term(params.get('search'))
        if search:
            norm = search.lower()
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=norm)
            )

        customer_id = (params.get('customer_id') or params.get('user_id') or '').strip()
        if customer_id:
            parsed_uid = AdminUserManagementService.parse_uuid_or_raise(customer_id)
            qs = qs.filter(user_id=parsed_uid)

        status_filter = (params.get('status') or '').strip().lower()
        if status_filter:
            if status_filter == 'active':
                qs = qs.filter(is_archived=False)
            elif status_filter == 'archived':
                qs = qs.filter(is_archived=True)
            else:
                raise ValidationError({'status': "Unsupported portfolio status. Use 'active' or 'archived'."})

        is_archived_raw = params.get('is_archived')
        if is_archived_raw not in (None, ''):
            is_arch = _parse_bool_param(is_archived_raw, 'is_archived', ('true', '1', 'archived'), ('false', '0', 'active'))
            qs = qs.filter(is_archived=is_arch)

        currency = (params.get('currency') or params.get('base_currency') or '').strip().upper()
        if currency:
            if currency not in SUPPORTED_CURRENCIES:
                raise ValidationError({'currency': f"Unsupported currency '{currency}'."})
            qs = qs.filter(base_currency=currency)

        ordering = (params.get('ordering') or '-created_at').strip()
        if ordering not in ALLOWED_ADMIN_PORTFOLIO_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported portfolio ordering '{ordering}'."})

        qs = cls._annotate_portfolio_counts(qs)
        if ordering in ('current_valuation', '-current_valuation'):
            qs = AdminUserManagementService.build_portfolio_reporting_valuation_annotations(qs)
            sql_order = '-computed_valuation' if ordering.startswith('-') else 'computed_valuation'
            return qs.order_by('sort_completeness_bucket', sql_order, 'id')

        if ordering in ('investment_count', '-investment_count'):
            sql_order = '-total_investment_count' if ordering.startswith('-') else 'total_investment_count'
            return qs.order_by(sql_order, 'id')

        return qs.order_by(ordering, 'id')

    @classmethod
    def serialize_portfolio_list_page(cls, portfolios: Iterable[Portfolio]) -> List[Dict[str, Any]]:
        portfolio_list = list(portfolios)
        if not portfolio_list:
            return []

        base_rows = AdminUserManagementService.serialize_portfolio_page(portfolio_list)
        by_pid = {row['id']: row for row in base_rows}

        missing_hidden_pids = [
            p.id for p in portfolio_list if not hasattr(p, 'hidden_investment_count')
        ]
        hidden_counts = (
            {
                str(row['portfolio_id']): row['c']
                for row in Investment.objects.using('default')
                .filter(portfolio_id__in=missing_hidden_pids, is_visible=False)
                .values('portfolio_id')
                .annotate(c=Count('id'))
            }
            if missing_hidden_pids
            else {}
        )

        enriched: List[Dict[str, Any]] = []
        for p in portfolio_list:
            pid = str(p.id)
            row = by_pid[pid]
            owner = getattr(p, 'user', None)
            enriched.append({
                'id': pid,
                'name': p.name,
                'base_currency': p.base_currency,
                'is_archived': p.is_archived,
                'customer': {
                    'id': str(owner.id) if owner else None,
                    'full_name': owner.full_name if owner else '',
                    'email': owner.email if owner else '',
                    'is_active': owner.is_active if owner else False,
                },
                'total_investment_count': getattr(p, 'total_investment_count', row['total_investment_count']),
                'active_investment_count': getattr(p, 'active_investment_count', row['active_investment_count']),
                'closed_investment_count': getattr(p, 'closed_investment_count', row['closed_investment_count']),
                'hidden_investment_count': getattr(p, 'hidden_investment_count', hidden_counts.get(pid, 0)),
                'current_valuation': row['current_valuation'],
                'active_valuation': row['active_valuation'],
                'active_current_valuation': row['active_current_valuation'],
                'closed_valuation': row['closed_valuation'],
                'closed_last_recorded_valuation': row['closed_last_recorded_valuation'],
                'total_recorded_valuation': row['total_recorded_valuation'],
                'combined_recorded_valuation': row['combined_recorded_valuation'],
                'valuation_status': row['valuation_status'],
                'is_complete': row['is_complete'],
                'verified_holdings_count': row['verified_holdings_count'],
                'unconverted_holdings_count': row['unconverted_holdings_count'],
                'missing_fx_count': row['missing_fx_count'],
                'missing_valuation_count': row['missing_valuation_count'],
                'unverified_valuation_count': row['unverified_valuation_count'],
                'stale_fx_holdings_count': row['stale_fx_holdings_count'],
                'included_holding_count': row['included_holding_count'],
                'excluded_holding_count': row['excluded_holding_count'],
                'active_valuation_completeness': row['active_valuation_completeness'],
                'closed_valuation_completeness': row['closed_valuation_completeness'],
                'reporting_currency': row['reporting_currency'],
                'reporting_valuation': row['reporting_valuation'],
                'reporting_unconverted_holdings_count': row['reporting_unconverted_holdings_count'],
                'created_at': p.created_at.isoformat() if p.created_at else None,
                'updated_at': p.updated_at.isoformat() if p.updated_at else None,
            })
        return enriched

    @classmethod
    def get_portfolio_detail_payload(cls, portfolio: Portfolio) -> Dict[str, Any]:
        eff_date = timezone.now().astimezone(MARKET_TZ).date()
        dst = (portfolio.base_currency or REPORTING_CURRENCY).upper().strip()
        inv_rows = list(
            Investment.objects.using('default')
            .filter(portfolio=portfolio)
            .values('id', 'category', 'currency', 'is_active', 'is_visible', 'current_value')
        )
        snapshot_inv_ids = FinancialCompletenessService.get_snapshot_investment_ids(r['id'] for r in inv_rows)
        rate_cache: Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]] = {}

        active_tracker = CompletenessTracker()
        closed_tracker = CompletenessTracker()
        total_count = len(inv_rows)
        visible_count = 0
        hidden_count = 0
        cat_totals: Dict[str, Decimal] = {}
        unconverted_by_currency: Dict[str, Dict[str, Any]] = {}

        for row in inv_rows:
            if row['is_visible']:
                visible_count += 1
            else:
                hidden_count += 1

            is_act = bool(row['is_active'])
            has_snap = row['id'] in snapshot_inv_ids
            src = (row['currency'] or dst).upper().strip()
            tracker = active_tracker if is_act else closed_tracker
            conv, val_state, fx_state = tracker.add_holding(
                raw_amount=row['current_value'],
                from_currency=src,
                reporting_currency=dst,
                as_of_date=eff_date,
                has_snapshot=has_snap,
                rate_cache=rate_cache,
            )

            if val_state != FinancialCompletenessService.VALUATION_MISSING and (
                conv is None or fx_state == FinancialCompletenessService.FX_MISSING
            ):
                dec_val = to_decimal(row['current_value'])
                bucket = unconverted_by_currency.setdefault(
                    src,
                    {
                        'currency': src,
                        'active_amount': Decimal('0.00'),
                        'closed_amount': Decimal('0.00'),
                        'total_amount': Decimal('0.00'),
                        'holdings_count': 0,
                    },
                )
                bucket['holdings_count'] += 1
                bucket['total_amount'] += dec_val
                if is_act:
                    bucket['active_amount'] += dec_val
                else:
                    bucket['closed_amount'] += dec_val
                continue

            if is_act and conv is not None:
                cat = row['category']
                cat_totals[cat] = cat_totals.get(cat, Decimal('0.00')) + conv

        active_val = quantize_currency(active_tracker.total_amount)
        closed_val = quantize_currency(closed_tracker.total_amount)
        combined_val = quantize_currency(active_val + closed_val)
        act_meta = active_tracker.to_metadata(reporting_currency=dst, as_of_date=eff_date)
        cls_meta = closed_tracker.to_metadata(reporting_currency=dst, as_of_date=eff_date)

        cat_labels = dict(AssetCategory.choices)
        category_allocation = []
        for cat_key, cat_val in sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True):
            pct = (
                ((cat_val / active_val) * Decimal('100')).quantize(Decimal('0.01'))
                if active_val > 0
                else Decimal('0.00')
            )
            category_allocation.append({
                'category': cat_key,
                'label': cat_labels.get(cat_key, cat_key.replace('_', ' ').title()),
                'market_value': str(quantize_currency(cat_val)),
                'percentage': str(pct),
            })

        unconverted_list = [
            {
                'currency': entry['currency'],
                'active_amount': str(quantize_currency(entry['active_amount'])),
                'closed_amount': str(quantize_currency(entry['closed_amount'])),
                'total_amount': str(quantize_currency(entry['total_amount'])),
                'holdings_count': entry['holdings_count'],
            }
            for entry in sorted(unconverted_by_currency.values(), key=lambda x: x['currency'])
        ]

        combined_missing_currencies = sorted(active_tracker.missing_fx_currencies | closed_tracker.missing_fx_currencies)
        combined_stale_currencies = sorted(active_tracker.stale_fx_currencies | closed_tracker.stale_fx_currencies)
        total_unconverted = active_tracker.missing_fx_count + closed_tracker.missing_fx_count
        total_stale = active_tracker.stale_fx_holdings_count + closed_tracker.stale_fx_holdings_count

        owner = portfolio.user
        return {
            'id': str(portfolio.id),
            'name': portfolio.name,
            'description': portfolio.description,
            'base_currency': dst,
            'is_archived': portfolio.is_archived,
            'created_at': portfolio.created_at.isoformat() if portfolio.created_at else None,
            'updated_at': portfolio.updated_at.isoformat() if portfolio.updated_at else None,
            'owner': {
                'id': str(owner.id),
                'full_name': owner.full_name,
                'email': owner.email,
                'is_active': owner.is_active,
                'is_demo': owner.is_demo,
            },
            'financial_summary': {
                'active_current_valuation': str(active_val),
                'closed_last_recorded_valuation': str(closed_val),
                'combined_recorded_valuation': str(combined_val),
                'active_valuation': str(active_val),
                'closed_valuation': str(closed_val),
                'total_recorded_valuation': str(combined_val),
                'total_current_valuation': str(combined_val),
                'valuation_currency': dst,
                'as_of_date': eff_date.isoformat(),
                'valuation_status': act_meta['valuation_status'],
                'is_complete': act_meta['is_complete'],
                'active_valuation_completeness': act_meta,
                'closed_valuation_completeness': cls_meta,
                'total_investments': total_count,
                'active_investments': active_tracker.total_holdings_count,
                'closed_investments': closed_tracker.total_holdings_count,
                'visible_investments': visible_count,
                'hidden_investments': hidden_count,
                'verified_holdings_count': act_meta['verified_holdings_count'],
                'unverified_valuation_count': act_meta['unverified_valuation_count'],
                'missing_valuation_count': act_meta['missing_valuation_count'],
                'missing_fx_count': total_unconverted,
                'unconverted_holdings_count': total_unconverted,
                'included_holding_count': act_meta['included_holding_count'],
                'excluded_holding_count': act_meta['excluded_holding_count'],
                'missing_fx_currencies': combined_missing_currencies,
                'stale_fx_holdings_count': total_stale,
                'stale_fx_currencies': combined_stale_currencies,
                'fx_freshness_status': (
                    'MISSING'
                    if total_unconverted > 0
                    else ('STALE' if total_stale > 0 else ('NOT_APPLICABLE' if total_count == 0 else 'EXACT'))
                ),
                'unconverted_currency_totals': unconverted_list,
            },
            'category_allocation': category_allocation,
        }

    @classmethod
    def _set_portfolio_archived(
        cls,
        *,
        actor: User,
        portfolio_id: uuid.UUID,
        archive: bool,
        reason: str,
    ) -> Dict[str, Any]:
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        if not clean_reason:
            raise ValidationError({'reason': 'A valid administrative reason is required.'})

        with transaction.atomic(using='default'):
            locked_actor = User.objects.using('default').select_for_update().get(pk=actor.pk)
            AdminAuthorizationService.require_authorized_admin(locked_actor)

            portfolio = (
                Portfolio.objects.using('default')
                .select_for_update()
                .filter(pk=portfolio_id)
                .first()
            )
            if portfolio is None:
                raise LookupError('Portfolio not found.')

            if archive and portfolio.is_archived:
                raise ValidationError({'is_archived': 'Portfolio is already archived.'})
            if not archive and not portfolio.is_archived:
                raise ValidationError({'is_archived': 'Portfolio is already active.'})

            previous_state = portfolio.is_archived
            portfolio.is_archived = archive
            portfolio.save(using='default', update_fields=['is_archived', 'updated_at'])

            action = 'PORTFOLIO_ARCHIVED' if archive else 'PORTFOLIO_RESTORED'
            audit = AdminAuditService.log_action(
                actor=locked_actor,
                action=action,
                target_type='Portfolio',
                target_id=str(portfolio.id),
                changes={
                    'is_archived': {
                        'before': previous_state,
                        'after': archive,
                    }
                },
                reason=clean_reason,
            )

        return {
            'id': str(portfolio.id),
            'name': portfolio.name,
            'is_archived': portfolio.is_archived,
            'audit_id': str(audit.id),
            'message': f"Portfolio {'archived' if archive else 'restored'} successfully.",
        }

    @classmethod
    def archive_portfolio(cls, *, actor: User, portfolio_id: uuid.UUID, reason: str) -> Dict[str, Any]:
        return cls._set_portfolio_archived(actor=actor, portfolio_id=portfolio_id, archive=True, reason=reason)

    @classmethod
    def restore_portfolio(cls, *, actor: User, portfolio_id: uuid.UUID, reason: str) -> Dict[str, Any]:
        return cls._set_portfolio_archived(actor=actor, portfolio_id=portfolio_id, archive=False, reason=reason)

    @classmethod
    def get_investments_queryset(
        cls,
        params: Dict[str, Any],
        *,
        fixed_portfolio: Optional[Portfolio] = None,
    ) -> QuerySet[Investment]:
        qs = Investment.objects.using('default').select_related(
            'user',
            'portfolio',
            'instrument',
            'cash_detail',
            'deposit_detail',
            'bond_detail',
            'equity_detail',
            'mutual_fund_detail',
            'gold_detail',
            'real_estate_detail',
            'crypto_detail',
        )

        if fixed_portfolio is not None:
            qs = qs.filter(portfolio=fixed_portfolio)
        else:
            portfolio_id = (params.get('portfolio_id') or '').strip()
            if portfolio_id:
                parsed_pid = AdminUserManagementService.parse_uuid_or_raise(portfolio_id)
                qs = qs.filter(portfolio_id=parsed_pid)

        customer_id = (params.get('customer_id') or params.get('user_id') or '').strip()
        if customer_id:
            parsed_uid = AdminUserManagementService.parse_uuid_or_raise(customer_id)
            qs = qs.filter(user_id=parsed_uid)

        category = (params.get('category') or '').strip()
        if category:
            if category not in AssetCategory.values:
                raise ValidationError({'category': f"Unsupported asset category '{category}'."})
            qs = qs.filter(category=category)

        is_active_raw = params.get('is_active') if params.get('is_active') not in (None, '') else params.get('lifecycle_status')
        if is_active_raw not in (None, ''):
            is_act = _parse_bool_param(is_active_raw, 'is_active', ('true', '1', 'active'), ('false', '0', 'closed'))
            qs = qs.filter(is_active=is_act)

        is_visible_raw = params.get('is_visible') if params.get('is_visible') not in (None, '') else params.get('visibility')
        if is_visible_raw not in (None, ''):
            is_vis = _parse_bool_param(is_visible_raw, 'is_visible', ('true', '1', 'visible'), ('false', '0', 'hidden'))
            qs = qs.filter(is_visible=is_vis)

        valuation_method = (params.get('valuation_method') or '').strip().upper()
        if valuation_method:
            if valuation_method not in ValuationMethod.values:
                raise ValidationError({'valuation_method': f"Unsupported valuation method '{valuation_method}'."})
            qs = qs.filter(valuation_method=valuation_method)

        currency = (params.get('currency') or '').strip().upper()
        if currency:
            if currency not in SUPPORTED_CURRENCIES:
                raise ValidationError({'currency': f"Unsupported currency '{currency}'."})
            qs = qs.filter(currency=currency)

        search = AdminUserManagementService.validate_search_term(params.get('search'))
        if search:
            norm = search.lower()
            qs = qs.filter(
                Q(display_name__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=norm)
                | Q(portfolio__name__icontains=search)
            )

        ordering = (params.get('ordering') or '-created_at').strip()
        if ordering not in ALLOWED_ADMIN_INVESTMENT_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported investment ordering '{ordering}'."})

        if ordering in ('acquisition_date', '-acquisition_date'):
            # Category-aware SQL Case matching extract_investment_details_and_date 1:1
            # (strictly excluding CashAccountDetail.balance_date, and never falling back
            # to deposit_detail__start_date when a bond_detail record exists).
            qs = qs.annotate(
                effective_acquisition_date=Coalesce(
                    'acquisition_date',
                    Case(
                        When(
                            category=AssetCategory.FIXED_INCOME,
                            bond_detail__isnull=False,
                            then=F('bond_detail__purchase_date'),
                        ),
                        When(
                            category=AssetCategory.FIXED_INCOME,
                            bond_detail__isnull=True,
                            deposit_detail__isnull=False,
                            then=F('deposit_detail__start_date'),
                        ),
                        When(category=AssetCategory.EQUITY, then=F('equity_detail__purchase_date')),
                        When(category=AssetCategory.MUTUAL_FUNDS, then=F('mutual_fund_detail__purchase_date')),
                        When(category=AssetCategory.GOLD, then=F('gold_detail__purchase_date')),
                        When(category=AssetCategory.REAL_ESTATE, then=F('real_estate_detail__acquisition_date')),
                        When(category=AssetCategory.CRYPTO, then=F('crypto_detail__purchase_date')),
                        default=Value(None),
                        output_field=DateField(),
                    ),
                    output_field=DateField(),
                )
            )
            expr = (
                F('effective_acquisition_date').desc(nulls_last=True)
                if ordering.startswith('-')
                else F('effective_acquisition_date').asc(nulls_last=True)
            )
            return qs.order_by(expr, 'id')

        if ordering in ('current_value', '-current_value'):
            qs = cls._annotate_investment_reporting_value(qs)
            expr = (
                F('effective_reporting_value').desc(nulls_last=True)
                if ordering.startswith('-')
                else F('effective_reporting_value').asc(nulls_last=True)
            )
            return qs.order_by(expr, 'id')

        return qs.order_by(ordering, 'id')

    @classmethod
    def get_investment_valuations_queryset(cls, inv: Investment) -> QuerySet[InvestmentValuation]:
        return (
            InvestmentValuation.objects.using('default')
            .filter(investment=inv)
            .order_by('-valuation_date', '-created_at', '-id')
        )

    @classmethod
    def get_investment_transactions_queryset(cls, inv: Investment) -> QuerySet[InvestmentTransaction]:
        return (
            InvestmentTransaction.objects.using('default')
            .filter(investment=inv)
            .order_by('-transaction_date', '-created_at', '-id')
        )

    @staticmethod
    def serialize_valuation_row(v: InvestmentValuation) -> Dict[str, Any]:
        return {
            'id': str(v.id),
            'valuation_date': v.valuation_date.isoformat() if v.valuation_date else None,
            'amount': str(v.amount),
            'currency': v.currency,
            'valuation_method': v.valuation_method,
            'source': v.source,
            'source_reference': v.source_reference or '',
            'observed_at': v.observed_at.isoformat() if v.observed_at else None,
            'notes': v.notes,
            'created_at': v.created_at.isoformat() if v.created_at else None,
        }

    @staticmethod
    def serialize_transaction_row(tx: InvestmentTransaction) -> Dict[str, Any]:
        return {
            'id': str(tx.id),
            'transaction_type': tx.transaction_type,
            'transaction_date': tx.transaction_date.isoformat() if tx.transaction_date else None,
            'units': str(tx.units) if tx.units is not None else None,
            'price_per_unit': str(tx.price_per_unit) if tx.price_per_unit is not None else None,
            'amount': str(tx.amount),
            'gross_amount': str(tx.gross_amount) if tx.gross_amount is not None else None,
            'fees': str(tx.fees),
            'taxes': str(tx.taxes),
            'net_cash_flow': str(tx.net_cash_flow) if tx.net_cash_flow is not None else None,
            'currency': tx.currency,
            'notes': tx.notes,
            'reversal_of_id': str(tx.reversal_of_id) if tx.reversal_of_id else None,
            'reversal_reason': sanitize_text_value(tx.reversal_reason, max_length=500) if tx.reversal_of_id else '',
            'created_at': tx.created_at.isoformat() if tx.created_at else None,
        }

    @classmethod
    def get_investment_detail_payload(cls, inv: Investment) -> Dict[str, Any]:
        acq_date, details = extract_investment_details_and_date(inv)
        serialized_details = {
            k: (v.isoformat() if hasattr(v, 'isoformat') else v)
            for k, v in details.items()
        }

        valuations_qs = cls.get_investment_valuations_queryset(inv).select_related('created_by')
        transactions_qs = cls.get_investment_transactions_queryset(inv)
        latest_val = valuations_qs.first()
        valuation_count = valuations_qs.count()
        transaction_count = transactions_qs.count()
        limit = cls.HISTORY_PREVIEW_LIMIT

        valuations_data = [cls.serialize_valuation_row(v) for v in valuations_qs[:limit]]
        transactions_data = [cls.serialize_transaction_row(tx) for tx in transactions_qs[:limit]]

        is_consistent = (
            (inv.is_active and inv.closed_date is None and not inv.closure_reason)
            or (not inv.is_active and inv.closed_date is not None and bool(inv.closure_reason))
        )

        owner = inv.user
        portfolio = inv.portfolio
        instrument_summary = None
        if inv.instrument_id:
            try:
                inst = inv.instrument
                if inst:
                    instrument_summary = f"{inst.symbol} - {inst.name} ({inst.asset_class})"
            except (ObjectDoesNotExist, AttributeError):
                logger.warning("Missing instrument relation on investment_id=%s", inv.id)
                instrument_summary = f"Instrument ({inv.instrument_id})"

        return {
            'id': str(inv.id),
            'display_name': inv.display_name,
            'category': inv.category,
            'asset_type': inv.asset_type,
            'currency': inv.currency,
            'notes': inv.notes,
            'valuation_method': inv.valuation_method,
            'initial_value': str(inv.initial_value) if inv.initial_value is not None else None,
            'current_value': str(inv.current_value) if inv.current_value is not None else None,
            'is_active': inv.is_active,
            'is_visible': inv.is_visible,
            'acquisition_date': acq_date.isoformat() if acq_date else None,
            'closed_date': inv.closed_date.isoformat() if inv.closed_date else None,
            'closure_reason': inv.closure_reason,
            'lifecycle_consistent': is_consistent,
            'created_at': inv.created_at.isoformat() if inv.created_at else None,
            'updated_at': inv.updated_at.isoformat() if inv.updated_at else None,
            'instrument_summary': instrument_summary,
            'owner': {
                'id': str(owner.id),
                'full_name': owner.full_name,
                'email': owner.email,
                'is_active': owner.is_active,
                'is_demo': owner.is_demo,
            },
            'portfolio': {
                'id': str(portfolio.id),
                'name': portfolio.name,
                'base_currency': portfolio.base_currency,
                'is_archived': portfolio.is_archived,
            },
            'latest_valuation': {
                'id': str(latest_val.id),
                'valuation_date': latest_val.valuation_date.isoformat() if latest_val.valuation_date else None,
                'amount': str(latest_val.amount),
                'currency': latest_val.currency,
                'valuation_method': latest_val.valuation_method,
                'source': latest_val.source,
                'created_at': latest_val.created_at.isoformat() if latest_val.created_at else None,
            } if latest_val else None,
            'asset_details': serialized_details,
            'valuation_count': valuation_count,
            'transaction_count': transaction_count,
            'preview_limit': limit,
            'has_more_valuations': valuation_count > limit,
            'has_more_transactions': transaction_count > limit,
            'valuations': valuations_data,
            'transactions': transactions_data,
        }

    ALLOWED_GLOBAL_VALUATION_ORDERINGS = frozenset(
        {'valuation_date', '-valuation_date', 'amount', '-amount', 'created_at', '-created_at'}
    )
    ALLOWED_GLOBAL_TRANSACTION_ORDERINGS = frozenset(
        {
            'transaction_date',
            '-transaction_date',
            'amount',
            '-amount',
            'net_cash_flow',
            '-net_cash_flow',
            'created_at',
            '-created_at',
        }
    )

    @staticmethod
    def _parse_optional_uuid_param(raw_val: Any, field_name: str) -> Optional[uuid.UUID]:
        if raw_val in (None, ''):
            return None
        try:
            return AdminUserManagementService.parse_uuid_or_raise(str(raw_val))
        except ValidationError as exc:
            raise ValidationError({field_name: f'Invalid UUID for {field_name}.'}) from exc

    @staticmethod
    def _validate_ledger_date_bounds(params: Dict[str, Any]) -> Tuple[Optional[date], Optional[date]]:
        date_from = parse_date_filter(params.get('date_from'), 'date_from')
        date_to = parse_date_filter(params.get('date_to'), 'date_to')
        if date_from and date_to and date_from > date_to:
            raise ValidationError({'date_range': 'date_from must be on or before date_to.'})
        return date_from, date_to

    @classmethod
    def _apply_global_ledger_scope(
        cls,
        qs: QuerySet,
        params: Dict[str, Any],
        *,
        user_prefix: str,
        portfolio_prefix: str,
        date_field: str,
    ) -> QuerySet:
        """Apply shared category, currency, demo_mode, entity UUID, and date range filters."""
        currency = (params.get('currency') or '').strip().upper()
        if currency:
            qs = qs.filter(currency__iexact=currency)

        category = (params.get('category') or '').strip()
        if category:
            qs = qs.filter(investment__category=category)

        demo_mode = str(params.get('demo_mode') or 'ALL').strip().upper()
        if demo_mode == 'GENUINE':
            qs = qs.filter(**{f'{user_prefix}is_demo': False})
        elif demo_mode == 'DEMO':
            qs = qs.filter(**{f'{user_prefix}is_demo': True})
        elif demo_mode != 'ALL':
            raise ValidationError({'demo_mode': f"Unsupported demo_mode '{demo_mode}'."})

        customer_uuid = cls._parse_optional_uuid_param(params.get('customer_id'), 'customer_id')
        if customer_uuid is not None:
            qs = qs.filter(**{f'{user_prefix}id': customer_uuid})

        portfolio_uuid = cls._parse_optional_uuid_param(params.get('portfolio_id'), 'portfolio_id')
        if portfolio_uuid is not None:
            qs = qs.filter(**{f'{portfolio_prefix}id': portfolio_uuid})

        investment_uuid = cls._parse_optional_uuid_param(params.get('investment_id'), 'investment_id')
        if investment_uuid is not None:
            qs = qs.filter(investment_id=investment_uuid)

        date_from, date_to = cls._validate_ledger_date_bounds(params)
        if date_from is not None:
            qs = qs.filter(**{f'{date_field}__gte': date_from})
        if date_to is not None:
            qs = qs.filter(**{f'{date_field}__lte': date_to})

        return qs

    @classmethod
    def get_global_valuations_queryset(cls, params: Dict[str, Any]) -> QuerySet[InvestmentValuation]:
        qs = InvestmentValuation.objects.using('default').select_related(
            'investment',
            'investment__user',
            'investment__portfolio',
            'created_by',
        )

        search = AdminUserManagementService.validate_search_term(params.get('search'))
        if search:
            norm = search.lower()
            qs = qs.filter(
                Q(investment__display_name__icontains=search)
                | Q(investment__portfolio__name__icontains=search)
                | Q(investment__user__full_name__icontains=search)
                | Q(investment__user__email__icontains=norm)
                | Q(source_reference__icontains=search)
            )

        valuation_method = (params.get('valuation_method') or '').strip()
        if valuation_method:
            qs = qs.filter(valuation_method=valuation_method)

        source = (params.get('source') or '').strip()
        if source:
            qs = qs.filter(source__iexact=source)

        qs = cls._apply_global_ledger_scope(
            qs,
            params,
            user_prefix='investment__user__',
            portfolio_prefix='investment__portfolio__',
            date_field='valuation_date',
        )

        ordering = (params.get('ordering') or '-valuation_date').strip()
        if ordering not in cls.ALLOWED_GLOBAL_VALUATION_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported ordering '{ordering}'."})

        return qs.order_by(ordering, '-created_at', '-id')

    @classmethod
    def serialize_global_valuation_row(cls, v: InvestmentValuation) -> Dict[str, Any]:
        payload = cls.serialize_valuation_row(v)
        inv = v.investment
        owner = inv.user
        portfolio = inv.portfolio
        payload.update(
            {
                'investment': {
                    'id': str(inv.id),
                    'display_name': inv.display_name,
                    'category': inv.category,
                    'asset_type': inv.asset_type,
                    'is_active': inv.is_active,
                },
                'portfolio': {
                    'id': str(portfolio.id),
                    'name': portfolio.name,
                    'is_archived': portfolio.is_archived,
                },
                'owner': {
                    'id': str(owner.id),
                    'full_name': owner.full_name,
                    'email': owner.email,
                    'is_active': owner.is_active,
                    'is_demo': owner.is_demo,
                },
                'created_by_email': v.created_by.email if v.created_by else None,
            }
        )
        return payload

    @classmethod
    def get_global_transactions_queryset(cls, params: Dict[str, Any]) -> QuerySet[InvestmentTransaction]:
        qs = InvestmentTransaction.objects.using('default').select_related(
            'investment',
            'portfolio',
            'user',
            'reversal_of',
        )

        search = AdminUserManagementService.validate_search_term(params.get('search'))
        if search:
            norm = search.lower()
            qs = qs.filter(
                Q(investment__display_name__icontains=search)
                | Q(portfolio__name__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=norm)
                | Q(notes__icontains=search)
            )

        tx_type = (params.get('transaction_type') or '').strip()
        if tx_type:
            qs = qs.filter(transaction_type__iexact=tx_type)

        if params.get('is_reversal') not in (None, ''):
            is_reversal = parse_bool_flag(params.get('is_reversal'), field_name='is_reversal')
            qs = qs.filter(reversal_of__isnull=not is_reversal)

        qs = cls._apply_global_ledger_scope(
            qs,
            params,
            user_prefix='user__',
            portfolio_prefix='portfolio__',
            date_field='transaction_date',
        )

        ordering = (params.get('ordering') or '-transaction_date').strip()
        if ordering not in cls.ALLOWED_GLOBAL_TRANSACTION_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported ordering '{ordering}'."})

        return qs.order_by(ordering, '-created_at', '-id')

    @classmethod
    def serialize_global_transaction_row(cls, tx: InvestmentTransaction) -> Dict[str, Any]:
        payload = cls.serialize_transaction_row(tx)
        inv = tx.investment
        owner = tx.user
        portfolio = tx.portfolio
        payload.update(
            {
                'investment': {
                    'id': str(inv.id),
                    'display_name': inv.display_name,
                    'category': inv.category,
                    'asset_type': inv.asset_type,
                    'is_active': inv.is_active,
                },
                'portfolio': {
                    'id': str(portfolio.id),
                    'name': portfolio.name,
                    'is_archived': portfolio.is_archived,
                },
                'owner': {
                    'id': str(owner.id),
                    'full_name': owner.full_name,
                    'email': owner.email,
                    'is_active': owner.is_active,
                    'is_demo': owner.is_demo,
                },
            }
        )
        return payload

    @classmethod
    def _lock_investment_and_actor(cls, *, actor: User, investment_id: uuid.UUID) -> tuple[User, Investment]:
        locked_actor = User.objects.using('default').select_for_update().get(pk=actor.pk)
        AdminAuthorizationService.require_authorized_admin(locked_actor)

        ref_pid = (
            Investment.objects.using('default')
            .filter(pk=investment_id)
            .values_list('portfolio_id', flat=True)
            .first()
        )
        if ref_pid is not None:
            Portfolio.objects.using('default').select_for_update().filter(pk=ref_pid).first()

        # Lock only the core Investment row (avoid LEFT OUTER JOIN with nullable detail relations under PostgreSQL FOR UPDATE).
        inv = (
            Investment.objects.using('default')
            .select_for_update()
            .filter(pk=investment_id)
            .first()
        )
        if inv is None:
            raise LookupError('Investment not found.')
        return locked_actor, inv

    @classmethod
    def close_investment(
        cls,
        *,
        actor: User,
        investment_id: uuid.UUID,
        closed_date: date,
        reason: str,
    ) -> Dict[str, Any]:
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        if not clean_reason:
            raise ValidationError({'reason': 'A non-empty closure reason is required.'})
        if closed_date is None:
            raise ValidationError({'closed_date': 'Closure date is required.'})
        if closed_date > timezone.now().astimezone(MARKET_TZ).date():
            raise ValidationError({'closed_date': 'Closure date cannot be in the future.'})

        with transaction.atomic(using='default'):
            locked_actor, inv = cls._lock_investment_and_actor(actor=actor, investment_id=investment_id)
            if not inv.is_active:
                raise ValidationError({'is_active': 'Investment is already closed.'})

            acq_date = resolve_acquisition_date(inv)
            inv.assert_valid_closure_date(closed_date, acquisition_date=acq_date)

            before = {
                'is_active': inv.is_active,
                'closed_date': inv.closed_date.isoformat() if inv.closed_date else None,
                'closure_reason': inv.closure_reason,
                'is_visible': inv.is_visible,
            }

            inv.is_active = False
            inv.closed_date = closed_date
            inv.closure_reason = clean_reason
            inv.save(using='default', update_fields=['is_active', 'closed_date', 'closure_reason', 'updated_at'])

            audit = AdminAuditService.log_action(
                actor=locked_actor,
                action='INVESTMENT_CLOSED',
                target_type='Investment',
                target_id=str(inv.id),
                changes={
                    'before': before,
                    'after': {
                        'is_active': inv.is_active,
                        'closed_date': inv.closed_date.isoformat(),
                        'closure_reason': inv.closure_reason,
                        'is_visible': inv.is_visible,
                    },
                },
                reason=clean_reason,
            )

        return {
            'id': str(inv.id),
            'is_active': inv.is_active,
            'is_visible': inv.is_visible,
            'closed_date': inv.closed_date.isoformat(),
            'closure_reason': inv.closure_reason,
            'audit_id': str(audit.id),
            'message': 'Investment closed successfully.',
        }

    @classmethod
    def reopen_investment(
        cls,
        *,
        actor: User,
        investment_id: uuid.UUID,
        reason: str,
    ) -> Dict[str, Any]:
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        if not clean_reason:
            raise ValidationError({'reason': 'A non-empty reopening reason is required.'})

        with transaction.atomic(using='default'):
            locked_actor, inv = cls._lock_investment_and_actor(actor=actor, investment_id=investment_id)
            if inv.is_active:
                raise ValidationError({'is_active': 'Investment is already active.'})

            before = {
                'is_active': inv.is_active,
                'closed_date': inv.closed_date.isoformat() if inv.closed_date else None,
                'closure_reason': inv.closure_reason,
                'is_visible': inv.is_visible,
            }

            inv.is_active = True
            inv.closed_date = None
            inv.closure_reason = None
            inv.save(using='default', update_fields=['is_active', 'closed_date', 'closure_reason', 'updated_at'])

            audit = AdminAuditService.log_action(
                actor=locked_actor,
                action='INVESTMENT_REOPENED',
                target_type='Investment',
                target_id=str(inv.id),
                changes={
                    'before': before,
                    'after': {
                        'is_active': inv.is_active,
                        'closed_date': None,
                        'closure_reason': None,
                        'is_visible': inv.is_visible,
                    },
                },
                reason=clean_reason,
            )

        return {
            'id': str(inv.id),
            'is_active': inv.is_active,
            'is_visible': inv.is_visible,
            'closed_date': None,
            'closure_reason': None,
            'audit_id': str(audit.id),
            'message': 'Investment reopened successfully.',
        }

    @classmethod
    def _set_investment_visibility(
        cls,
        *,
        actor: User,
        investment_id: uuid.UUID,
        visible: bool,
        reason: str,
    ) -> Dict[str, Any]:
        clean_reason = sanitize_text_value(reason, max_length=MAX_AUDIT_REASON_LENGTH)
        if not clean_reason:
            raise ValidationError({'reason': 'A non-empty visibility reason is required.'})

        with transaction.atomic(using='default'):
            locked_actor, inv = cls._lock_investment_and_actor(actor=actor, investment_id=investment_id)
            if not visible and not inv.is_visible:
                raise ValidationError({'is_visible': 'Investment is already hidden from customer view.'})
            if visible and inv.is_visible:
                raise ValidationError({'is_visible': 'Investment is already visible to customers.'})

            previous_vis = inv.is_visible
            inv.is_visible = visible
            inv.save(using='default', update_fields=['is_visible', 'updated_at'])

            action = 'INVESTMENT_VISIBILITY_RESTORED' if visible else 'INVESTMENT_HIDDEN'
            audit = AdminAuditService.log_action(
                actor=locked_actor,
                action=action,
                target_type='Investment',
                target_id=str(inv.id),
                changes={
                    'before': {'is_visible': previous_vis, 'is_active': inv.is_active},
                    'after': {'is_visible': inv.is_visible, 'is_active': inv.is_active},
                },
                reason=clean_reason,
            )

        return {
            'id': str(inv.id),
            'is_active': inv.is_active,
            'is_visible': inv.is_visible,
            'audit_id': str(audit.id),
            'message': (
                'Investment visibility restored to customer.'
                if visible
                else 'Investment hidden from customer interface.'
            ),
        }

    @classmethod
    def hide_investment(cls, *, actor: User, investment_id: uuid.UUID, reason: str) -> Dict[str, Any]:
        return cls._set_investment_visibility(actor=actor, investment_id=investment_id, visible=False, reason=reason)

    @classmethod
    def restore_investment_visibility(cls, *, actor: User, investment_id: uuid.UUID, reason: str) -> Dict[str, Any]:
        return cls._set_investment_visibility(actor=actor, investment_id=investment_id, visible=True, reason=reason)

    @staticmethod
    def _classify_asset_identity(inv: Investment) -> Tuple[str, str, str, Optional[Decimal], str]:
        """Return `(group_key, asset_label, sublabel, quantity, unit_label)` for an Investment."""
        from apps.admin_panel.admin_helpers import _safe_rel

        cat = inv.category
        if cat == AssetCategory.CRYPTO:
            d = _safe_rel(inv, 'crypto_detail')
            if d is not None:
                sym = (d.symbol or 'CRYPTO').strip().upper()
                return (
                    f"crypto:{sym}",
                    f"{sym} — {d.token_name}" if d.token_name else sym,
                    d.network or 'Crypto',
                    d.quantity,
                    sym,
                )
        elif cat == AssetCategory.EQUITY:
            d = _safe_rel(inv, 'equity_detail')
            if d is not None:
                sym = (d.symbol or 'EQUITY').strip().upper()
                exch = (d.exchange or '').strip().upper()
                return (
                    f"equity:{sym}:{exch}",
                    f"{sym} — {d.company_name}" if d.company_name else sym,
                    exch or 'Equity',
                    d.quantity,
                    'shares',
                )
        elif cat == AssetCategory.MUTUAL_FUNDS:
            d = _safe_rel(inv, 'mutual_fund_detail')
            if d is not None:
                scheme = (d.scheme_name or inv.display_name).strip()
                return (
                    f"mf:{scheme.lower()}",
                    scheme,
                    d.amc_name or 'Mutual Fund',
                    d.units,
                    'units',
                )
        elif cat == AssetCategory.FIXED_INCOME:
            bond = _safe_rel(inv, 'bond_detail')
            if bond is not None:
                name = (bond.bond_name or inv.display_name).strip()
                return (
                    f"bond:{name.lower()}",
                    name,
                    bond.issuer_name or bond.bond_type or 'Bond',
                    bond.quantity,
                    'bonds',
                )
            dep = _safe_rel(inv, 'deposit_detail')
            if dep is not None:
                inst = (dep.institution_name or inv.display_name).strip()
                dep_type = (dep.deposit_type or 'DEPOSIT').strip()
                return (
                    f"deposit:{inst.lower()}:{dep_type.lower()}",
                    inst,
                    dep_type.replace('_', ' ').title(),
                    None,
                    '',
                )
        elif cat == AssetCategory.CASH:
            d = _safe_rel(inv, 'cash_detail')
            if d is not None:
                bank = (d.bank_name or inv.display_name).strip()
                acct_type = (d.account_type or 'CASH').strip()
                return (
                    f"cash:{bank.lower()}:{acct_type.lower()}",
                    bank,
                    acct_type.replace('_', ' ').title(),
                    None,
                    '',
                )
        elif cat == AssetCategory.GOLD:
            d = _safe_rel(inv, 'gold_detail')
            if d is not None:
                name = (d.item_name or inv.display_name).strip()
                gtype = (d.gold_type or 'GOLD').strip()
                return (
                    f"gold:{gtype.lower()}:{name.lower()}",
                    name,
                    gtype.replace('_', ' ').title(),
                    d.weight_grams,
                    'g' if d.weight_grams is not None else '',
                )
        elif cat == AssetCategory.REAL_ESTATE:
            d = _safe_rel(inv, 'real_estate_detail')
            if d is not None:
                name = (d.property_name or d.property_type or inv.display_name).strip()
                loc = ', '.join(part for part in (d.city, d.state) if part) or d.property_type
                return (
                    f"re:{(d.property_type or '').lower()}:{loc.lower()}:{name.lower()}",
                    name,
                    loc,
                    d.area,
                    d.area_unit if d.area is not None else '',
                )

        fallback_name = (inv.display_name or inv.asset_type or 'Holding').strip()
        return (
            f"other:{cat}:{inv.asset_type.lower()}:{fallback_name.lower()}",
            fallback_name,
            inv.asset_type,
            None,
            '',
        )

    @classmethod
    def get_asset_holdings_breakdown(cls, params: Dict[str, Any]) -> Dict[str, Any]:
        """Group holdings by canonical asset and list each specific user holding & quantity."""
        from apps.admin_panel.admin_helpers import format_decimal_clean
        from apps.analytics.services.admin_analytics_service import AdminAnalyticsService

        raw_mode = (params.get('demo_mode') or AdminAnalyticsService.MODE_COMBINED).strip().upper()
        if raw_mode not in AdminAnalyticsService.VALID_MODES:
            raise ValidationError({'demo_mode': f"Unsupported demo_mode '{raw_mode}'."})

        dst_curr = (params.get('reporting_currency') or REPORTING_CURRENCY).strip().upper()
        if dst_curr not in SUPPORTED_CURRENCIES:
            raise ValidationError({'reporting_currency': f"Unsupported currency '{dst_curr}'."})

        category = (params.get('category') or '').strip()
        if category and category not in AssetCategory.values:
            raise ValidationError({'category': f"Unsupported asset category '{category}'."})

        is_active_raw = params.get('is_active')
        is_active_filter = None
        if is_active_raw not in (None, ''):
            is_active_filter = _parse_bool_param(is_active_raw, 'is_active', ('true', '1', 'active'), ('false', '0', 'closed'))

        search = AdminUserManagementService.validate_search_term(params.get('search'))
        ordering = (params.get('ordering') or '-total_current_value').strip()
        allowed_orderings = {
            '-total_current_value',
            'total_current_value',
            '-holder_count',
            'holder_count',
            'asset_label',
            '-asset_label',
        }
        if ordering not in allowed_orderings:
            raise ValidationError({'ordering': f"Unsupported ordering '{ordering}'."})

        try:
            page = int(params.get('page') or 1)
        except (ValueError, TypeError) as exc:
            raise ValidationError({'page': 'page must be a positive integer.'}) from exc
        if page < 1:
            raise ValidationError({'page': 'page must be >= 1.'})

        try:
            page_size = int(params.get('page_size') or 20)
        except (ValueError, TypeError) as exc:
            raise ValidationError({'page_size': 'page_size must be an integer between 1 and 100.'}) from exc
        if page_size < 1 or page_size > 100:
            raise ValidationError({'page_size': 'page_size must be between 1 and 100.'})

        qs = (
            Investment.objects.using('default')
            .select_related(
                'user',
                'portfolio',
                'cash_detail',
                'deposit_detail',
                'bond_detail',
                'equity_detail',
                'mutual_fund_detail',
                'gold_detail',
                'real_estate_detail',
                'crypto_detail',
            )
        )
        if raw_mode == AdminAnalyticsService.MODE_GENUINE_ONLY:
            qs = qs.filter(user__is_demo=False)
        elif raw_mode == AdminAnalyticsService.MODE_DEMO_ONLY:
            qs = qs.filter(user__is_demo=True)

        if category:
            qs = qs.filter(category=category)
        if is_active_filter is not None:
            qs = qs.filter(is_active=is_active_filter)

        eff_date = timezone.now().astimezone(MARKET_TZ).date()
        rate_cache: Dict[str, Optional[Decimal]] = {}
        cat_labels = dict(AssetCategory.choices)

        search_lower = search.lower() if search else ''
        groups: Dict[str, Dict[str, Any]] = {}
        distinct_holder_ids = set()
        summary_current = Decimal('0.00')
        summary_initial = Decimal('0.00')
        summary_holdings = 0
        summary_unconverted = 0

        for inv in qs.iterator(chunk_size=500):
            group_key, asset_label, sublabel, qty_val, unit_label = cls._classify_asset_identity(inv)
            owner = inv.user
            pf = inv.portfolio

            if search_lower:
                haystack = ' '.join([
                    asset_label,
                    sublabel,
                    inv.display_name or '',
                    inv.asset_type or '',
                    owner.full_name or '',
                    owner.email or '',
                    pf.name if pf else '',
                ]).lower()
                if search_lower not in haystack:
                    continue

            src_curr = (inv.currency or dst_curr).upper()
            raw_curr = to_decimal(inv.current_value)
            raw_init = to_decimal(inv.initial_value)

            if src_curr not in rate_cache:
                fx_rate, _ = FXConversionService.get_rate(src_curr, dst_curr, eff_date)
                rate_cache[src_curr] = fx_rate
            fx_rate = rate_cache[src_curr]

            conv_curr = quantize_currency(raw_curr * fx_rate) if (raw_curr is not None and fx_rate is not None) else None
            conv_init = quantize_currency(raw_init * fx_rate) if (raw_init is not None and fx_rate is not None) else None

            grp = groups.setdefault(
                group_key,
                {
                    'asset_key': group_key,
                    'category': inv.category,
                    'category_label': cat_labels.get(inv.category, inv.category),
                    'asset_label': asset_label,
                    'sublabel': sublabel,
                    'reporting_currency': dst_curr,
                    'unit_labels': set(),
                    'total_quantity': Decimal('0'),
                    'has_quantity': True,
                    'total_initial_value': Decimal('0.00'),
                    'total_current_value': Decimal('0.00'),
                    'unconverted_holdings_count': 0,
                    'user_ids': set(),
                    'holders': [],
                },
            )

            grp['user_ids'].add(inv.user_id)
            distinct_holder_ids.add(inv.user_id)
            summary_holdings += 1

            if qty_val is not None:
                grp['total_quantity'] += Decimal(qty_val)
                grp['unit_labels'].add(unit_label)
            else:
                grp['has_quantity'] = False

            if conv_curr is not None:
                grp['total_current_value'] += conv_curr
                summary_current += conv_curr
            else:
                grp['unconverted_holdings_count'] += 1
                summary_unconverted += 1

            if conv_init is not None:
                grp['total_initial_value'] += conv_init
                summary_initial += conv_init

            acq_date = resolve_acquisition_date(inv)
            grp['holders'].append({
                'investment_id': str(inv.id),
                'display_name': inv.display_name,
                'user': {
                    'id': str(owner.id),
                    'full_name': owner.full_name,
                    'email': owner.email,
                    'is_active': owner.is_active,
                    'is_demo': owner.is_demo,
                },
                'portfolio': {
                    'id': str(pf.id) if pf else None,
                    'name': pf.name if pf else '',
                    'is_archived': pf.is_archived if pf else False,
                },
                'quantity': format_decimal_clean(qty_val, min_decimals=0, max_decimals=8) if qty_val is not None else None,
                'unit_label': unit_label,
                'currency': src_curr,
                'initial_value': str(quantize_currency(raw_init)) if raw_init is not None else None,
                'current_value': str(quantize_currency(raw_curr)) if raw_curr is not None else None,
                'reporting_current_value': str(quantize_currency(conv_curr)) if conv_curr is not None else None,
                '_sort_val': conv_curr if conv_curr is not None else (raw_curr or Decimal('0')),
                'is_active': inv.is_active,
                'is_visible': inv.is_visible,
                'acquisition_date': acq_date.isoformat() if acq_date else None,
            })

        compiled_groups: List[Dict[str, Any]] = []
        for grp in groups.values():
            total_curr = grp['total_current_value']
            holders = sorted(grp['holders'], key=lambda h: h['_sort_val'], reverse=True)
            for h in holders:
                sort_v = h.pop('_sort_val')
                if total_curr > 0 and h['reporting_current_value'] is not None:
                    pct = ((sort_v / total_curr) * Decimal('100')).quantize(Decimal('0.01'))
                    h['share_percentage'] = str(pct)
                else:
                    h['share_percentage'] = '0.00'

            single_unit = (
                next(iter(grp['unit_labels']))
                if grp['has_quantity'] and len(grp['unit_labels']) == 1
                else ''
            )
            compiled_groups.append({
                'asset_key': grp['asset_key'],
                'category': grp['category'],
                'category_label': grp['category_label'],
                'asset_label': grp['asset_label'],
                'sublabel': grp['sublabel'],
                'holder_count': len(grp['user_ids']),
                'holding_count': len(holders),
                'total_quantity': (
                    format_decimal_clean(grp['total_quantity'], min_decimals=0, max_decimals=8)
                    if grp['has_quantity'] and len(grp['unit_labels']) == 1
                    else None
                ),
                'unit_label': single_unit,
                'reporting_currency': dst_curr,
                'total_initial_value': str(quantize_currency(grp['total_initial_value'])),
                'total_current_value': str(quantize_currency(total_curr)),
                '_sort_val': total_curr,
                'unconverted_holdings_count': grp['unconverted_holdings_count'],
                'holders': holders,
            })

        if ordering == '-total_current_value':
            compiled_groups.sort(key=lambda g: (g['_sort_val'], g['asset_label']), reverse=True)
        elif ordering == 'total_current_value':
            compiled_groups.sort(key=lambda g: (g['_sort_val'], g['asset_label']))
        elif ordering == '-holder_count':
            compiled_groups.sort(key=lambda g: (g['holder_count'], g['_sort_val']), reverse=True)
        elif ordering == 'holder_count':
            compiled_groups.sort(key=lambda g: (g['holder_count'], g['asset_label']))
        elif ordering == 'asset_label':
            compiled_groups.sort(key=lambda g: g['asset_label'].lower())
        else:
            compiled_groups.sort(key=lambda g: g['asset_label'].lower(), reverse=True)

        for g in compiled_groups:
            g.pop('_sort_val', None)

        total_count = len(compiled_groups)
        start = (page - 1) * page_size
        end = start + page_size
        sliced = compiled_groups[start:end]

        return {
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'next': page + 1 if end < total_count else None,
            'previous': page - 1 if page > 1 else None,
            'reporting_currency': dst_curr,
            'demo_mode': raw_mode,
            'summary': {
                'unique_assets': total_count,
                'total_holdings': summary_holdings,
                'distinct_holders': len(distinct_holder_ids),
                'total_current_value': str(quantize_currency(summary_current)),
                'total_initial_value': str(quantize_currency(summary_initial)),
                'unconverted_holdings_count': summary_unconverted,
            },
            'results': sliced,
        }
