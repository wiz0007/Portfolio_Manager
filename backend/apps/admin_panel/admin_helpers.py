"""Shared formatting, XSS-safe link builders, and aggregation helpers for Django Admin."""
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, Optional, Tuple

from django.core.exceptions import ObjectDoesNotExist
from django.db import DatabaseError
from django.db.models import Count, Sum
from django.urls import reverse
from django.utils.html import format_html, format_html_join

ALLOWED_BADGE_TONES = frozenset({
    'active',
    'closed',
    'hidden',
    'archived',
    'verified',
    'demo',
    'staff',
    'super',
    'neutral',
})

ASSET_DETAIL_RELATIONS = (
    'equity_detail',
    'crypto_detail',
    'mutual_fund_detail',
    'bond_detail',
    'deposit_detail',
    'cash_detail',
    'gold_detail',
    'real_estate_detail',
)


def admin_change_url(obj: Any) -> str:
    """Return the Django Admin change URL for any registered model instance."""
    return reverse(f'admin:{obj._meta.app_label}_{obj._meta.model_name}_change', args=[obj.pk])


def admin_changelist_url(model: Any) -> str:
    """Return the Django Admin changelist URL for any registered model class."""
    return reverse(f'admin:{model._meta.app_label}_{model._meta.model_name}_changelist')


def admin_change_link(obj: Any, label: Optional[str] = None, subtitle: Optional[str] = None):
    """Build a safe HTML link to an object's Django Admin detail page."""
    if obj is None:
        return '—'
    text = str(label if label is not None else obj)
    url = admin_change_url(obj)
    if subtitle:
        return format_html(
            '<a class="pm-link" href="{}">{}</a><div class="pm-subtext">{}</div>',
            url,
            text,
            str(subtitle),
        )
    return format_html('<a class="pm-link" href="{}">{}</a>', url, text)


def status_badge(label: str, tone: str = 'neutral'):
    """Render a small CSS badge pill using only whitelisted tone names."""
    safe_tone = tone if tone in ALLOWED_BADGE_TONES else 'neutral'
    return format_html('<span class="pm-badge pm-badge--{}">{}</span>', safe_tone, label)


def format_decimal_clean(value: Any, *, min_decimals: int = 2, max_decimals: int = 8) -> str:
    """Format numeric amounts cleanly with commas while keeping fractional precision for crypto."""
    if value is None or value == '':
        return '—'
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return str(value)

    if dec == 0:
        return f"0.{'0' * min_decimals}" if min_decimals > 0 else '0'

    normalized = dec.normalize()
    text = format(normalized, 'f')
    if '.' in text:
        int_part, frac_part = text.split('.', 1)
        frac_part = frac_part[:max_decimals].rstrip('0')
    else:
        int_part, frac_part = text, ''

    if len(frac_part) < min_decimals:
        frac_part = frac_part.ljust(min_decimals, '0')

    try:
        formatted_int = f"{int(int_part):,}"
    except ValueError:
        formatted_int = int_part

    return f"{formatted_int}.{frac_part}" if frac_part else formatted_int


def format_money(amount: Any, currency: str = '') -> str:
    """Format monetary values cleanly with optional leading ISO currency code."""
    if amount is None or amount == '':
        return '—'
    num_str = format_decimal_clean(amount, min_decimals=2, max_decimals=2)
    curr = (currency or '').strip().upper()
    return f"{curr} {num_str}" if curr else num_str


def format_quantity(value: Any, unit: str = '') -> str:
    """Format quantities/units cleanly without redundant trailing fractional zeroes."""
    if value is None or value == '':
        return '—'
    num_str = format_decimal_clean(value, min_decimals=0, max_decimals=8)
    clean_unit = (unit or '').strip()
    return f"{num_str} {clean_unit}" if clean_unit else num_str


def _safe_rel(inv: Any, rel_name: str):
    try:
        return getattr(inv, rel_name)
    except (ObjectDoesNotExist, AttributeError):
        return None


def resolve_asset_detail_object(inv: Any) -> Tuple[Optional[Any], str, str]:
    """Return `(detail_obj, short_label, qty_summary)` for an Investment instance."""
    if inv is None:
        return None, '—', ''

    d = _safe_rel(inv, 'crypto_detail')
    if d is not None:
        return d, f"{d.symbol} ({d.token_name})", format_quantity(d.quantity, d.symbol)

    d = _safe_rel(inv, 'equity_detail')
    if d is not None:
        return d, f"{d.symbol} ({d.company_name})", format_quantity(d.quantity, 'sh')

    d = _safe_rel(inv, 'mutual_fund_detail')
    if d is not None:
        return d, d.scheme_name, format_quantity(d.units, 'units')

    d = _safe_rel(inv, 'bond_detail')
    if d is not None:
        return d, d.bond_name, format_quantity(d.quantity, 'bonds')

    d = _safe_rel(inv, 'deposit_detail')
    if d is not None:
        return d, f"{d.institution_name} ({d.deposit_type})", format_money(d.principal_amount, getattr(inv, 'currency', ''))

    d = _safe_rel(inv, 'cash_detail')
    if d is not None:
        return d, f"{d.bank_name} ({d.account_type})", format_money(d.current_balance, getattr(inv, 'currency', ''))

    d = _safe_rel(inv, 'gold_detail')
    if d is not None:
        qty = format_quantity(d.weight_grams, 'g') if d.weight_grams is not None else d.gold_type
        return d, d.item_name, qty

    d = _safe_rel(inv, 'real_estate_detail')
    if d is not None:
        loc = d.city or d.state
        return d, d.property_name or d.property_type, loc

    return None, 'No sub-detail', ''


def batch_user_holdings_summary(user_ids: Iterable[Any]) -> Dict[Any, Dict[str, Any]]:
    """Aggregate portfolio counts, investment counts, and per-currency totals in 2 SQL queries."""
    id_list = [uid for uid in user_ids if uid]
    if not id_list:
        return {}

    from apps.assets.models.investment import Investment
    from apps.portfolios.models import Portfolio

    data: Dict[Any, Dict[str, Any]] = {
        uid: {
            'portfolios_total': 0,
            'portfolios_active': 0,
            'investments_total': 0,
            'investments_active': 0,
            'currencies': {},
        }
        for uid in id_list
    }

    for row in (
        Portfolio.objects.using('default')
        .filter(user_id__in=id_list)
        .values('user_id', 'is_archived')
        .annotate(c=Count('id'))
    ):
        entry = data[row['user_id']]
        entry['portfolios_total'] += row['c']
        if not row['is_archived']:
            entry['portfolios_active'] += row['c']

    for row in (
        Investment.objects.using('default')
        .filter(user_id__in=id_list)
        .values('user_id', 'currency', 'is_active')
        .annotate(
            c=Count('id'),
            invested=Sum('initial_value'),
            current=Sum('current_value'),
        )
    ):
        entry = data[row['user_id']]
        entry['investments_total'] += row['c']
        if row['is_active']:
            entry['investments_active'] += row['c']
        curr = (row['currency'] or 'INR').upper()
        bucket = entry['currencies'].setdefault(
            curr,
            {'invested': Decimal('0.00'), 'current': Decimal('0.00'), 'active_current': Decimal('0.00')},
        )
        bucket['invested'] += row['invested'] or Decimal('0.00')
        bucket['current'] += row['current'] or Decimal('0.00')
        if row['is_active']:
            bucket['active_current'] += row['current'] or Decimal('0.00')

    return data


def batch_portfolio_holdings_summary(portfolio_ids: Iterable[Any]) -> Dict[Any, Dict[str, Any]]:
    """Aggregate holding counts and per-currency invested/current totals for portfolios."""
    id_list = [pid for pid in portfolio_ids if pid]
    if not id_list:
        return {}

    from apps.assets.models.investment import Investment

    data: Dict[Any, Dict[str, Any]] = {
        pid: {'total': 0, 'active': 0, 'currencies': {}}
        for pid in id_list
    }
    for row in (
        Investment.objects.using('default')
        .filter(portfolio_id__in=id_list)
        .values('portfolio_id', 'currency', 'is_active')
        .annotate(c=Count('id'), invested=Sum('initial_value'), current=Sum('current_value'))
    ):
        entry = data[row['portfolio_id']]
        entry['total'] += row['c']
        if row['is_active']:
            entry['active'] += row['c']
        curr = (row['currency'] or 'INR').upper()
        bucket = entry['currencies'].setdefault(
            curr,
            {'invested': Decimal('0.00'), 'current': Decimal('0.00')},
        )
        bucket['invested'] += row['invested'] or Decimal('0.00')
        bucket['current'] += row['current'] or Decimal('0.00')

    return data


def format_currency_summary_lines(currencies_map: Dict[str, Dict[str, Decimal]], *, show_invested: bool = False):
    """Render concise HTML currency totals summary from aggregated `{currency: {...}}`."""
    if not currencies_map:
        return format_html('<span class="pm-subtext">{}</span>', 'No holdings')

    ordered = sorted(currencies_map.items(), key=lambda kv: kv[1].get('current', Decimal('0')), reverse=True)
    if show_invested:
        return format_html_join(
            '',
            '<div class="pm-metric-line"><strong>{}</strong> <span class="pm-subtext">(Init {})</span></div>',
            (
                (format_money(vals['current'], curr), format_money(vals['invested'], curr))
                for curr, vals in ordered
            ),
        )
    return format_html_join(
        '',
        '<div class="pm-metric-line"><strong>{}</strong></div>',
        ((format_money(vals['current'], curr),) for curr, vals in ordered),
    )


def build_user_holdings_summary_html(user: Any):
    """Render a full category + currency holdings breakdown panel for CustomUserAdmin detail view."""
    if user is None or not getattr(user, 'pk', None):
        return '—'

    from apps.assets.models.investment import AssetCategory, Investment
    from apps.portfolios.models import Portfolio

    p_count = Portfolio.objects.using('default').filter(user=user).count()
    invs = list(
        Investment.objects.using('default')
        .filter(user=user)
        .values('category', 'currency', 'initial_value', 'current_value', 'is_active')
    )
    if not invs and p_count == 0:
        return format_html('<span class="pm-subtext">This user does not have any portfolios or holdings yet.</span>')

    by_currency: Dict[str, Dict[str, Decimal]] = defaultdict(
        lambda: {'invested': Decimal('0'), 'current': Decimal('0'), 'active_current': Decimal('0')}
    )
    by_category: Dict[Tuple[str, str], Dict[str, Any]] = {}
    cat_labels = dict(AssetCategory.choices)

    for row in invs:
        curr = (row['currency'] or 'INR').upper()
        init_v = row['initial_value'] or Decimal('0')
        curr_v = row['current_value'] or Decimal('0')
        by_currency[curr]['invested'] += init_v
        by_currency[curr]['current'] += curr_v
        if row['is_active']:
            by_currency[curr]['active_current'] += curr_v

        key = (row['category'], curr)
        bucket = by_category.setdefault(
            key,
            {
                'category': row['category'],
                'label': cat_labels.get(row['category'], row['category']),
                'currency': curr,
                'count': 0,
                'active_count': 0,
                'invested': Decimal('0'),
                'current': Decimal('0'),
            },
        )
        bucket['count'] += 1
        if row['is_active']:
            bucket['active_count'] += 1
        bucket['invested'] += init_v
        bucket['current'] += curr_v

    inv_changelist = admin_changelist_url(Investment)
    pf_changelist = admin_changelist_url(Portfolio)

    currency_cards = format_html_join(
        '',
        '<div class="pm-inline-stat">'
        '<div class="pm-inline-stat__label">{} Holdings Total</div>'
        '<div class="pm-inline-stat__value">{}</div>'
        '<div class="pm-inline-stat__sub">Invested: {} · Active: {}</div>'
        '</div>',
        (
            (
                curr,
                format_money(vals['current'], curr),
                format_money(vals['invested'], curr),
                format_money(vals['active_current'], curr),
            )
            for curr, vals in sorted(by_currency.items(), key=lambda x: x[1]['current'], reverse=True)
        ),
    )

    category_rows = format_html_join(
        '',
        '<tr>'
        '<td><a class="pm-link" href="{}?user__id__exact={}&amp;category={}">{}</a></td>'
        '<td>{} / {}</td>'
        '<td>{}</td>'
        '<td class="pm-num">{}</td>'
        '<td class="pm-num"><strong>{}</strong></td>'
        '</tr>',
        (
            (
                inv_changelist,
                user.pk,
                b['category'],
                b['label'],
                b['active_count'],
                b['count'],
                b['currency'],
                format_money(b['invested'], b['currency']),
                format_money(b['current'], b['currency']),
            )
            for b in sorted(by_category.values(), key=lambda x: x['current'], reverse=True)
        ),
    )

    return format_html(
        '<div class="pm-user-holdings-panel">'
        '<div class="pm-inline-stats">'
        '<div class="pm-inline-stat">'
        '<div class="pm-inline-stat__label">Portfolios &amp; Holdings</div>'
        '<div class="pm-inline-stat__value">{p_count} portfolios · {inv_count} holdings</div>'
        '<div class="pm-inline-stat__sub">'
        '<a class="pm-link" href="{pf_url}?user__id__exact={uid}">View Portfolios</a> · '
        '<a class="pm-link" href="{inv_url}?user__id__exact={uid}">View All Holdings</a>'
        '</div>'
        '</div>'
        '{currency_cards}'
        '</div>'
        '{cat_section}'
        '</div>',
        p_count=p_count,
        inv_count=len(invs),
        pf_url=pf_changelist,
        inv_url=inv_changelist,
        uid=user.pk,
        currency_cards=currency_cards,
        cat_section=(
            format_html(
                '<table class="pm-mini-table">'
                '<thead><tr><th>Category</th><th>Active / Total</th><th>Currency</th>'
                '<th class="pm-num">Initial Value</th><th class="pm-num">Current Value</th></tr></thead>'
                '<tbody>{}</tbody>'
                '</table>',
                category_rows,
            )
            if by_category
            else ''
        ),
    )


def build_django_admin_overview_stats() -> Dict[str, Any]:
    """Return fast operational database stats for the Django Admin dashboard home."""
    from apps.admin_panel.models import AdminAuditLog
    from apps.assets.models.investment import Investment
    from apps.portfolios.models import Portfolio
    from apps.users.models import User

    stats: Dict[str, Any] = {
        'available': False,
        'total_users': 0,
        'active_users': 0,
        'demo_users': 0,
        'total_portfolios': 0,
        'active_portfolios': 0,
        'total_investments': 0,
        'active_investments': 0,
        'audit_log_count': 0,
        'currency_totals': [],
        'quick_links': [],
    }
    try:
        user_aggs = User.objects.using('default').aggregate(
            total=Count('id'),
        )
        stats['total_users'] = user_aggs['total'] or 0
        stats['active_users'] = User.objects.using('default').filter(is_active=True).count()
        stats['demo_users'] = User.objects.using('default').filter(is_demo=True).count()
        stats['total_portfolios'] = Portfolio.objects.using('default').count()
        stats['active_portfolios'] = Portfolio.objects.using('default').filter(is_archived=False).count()
        stats['total_investments'] = Investment.objects.using('default').count()
        stats['active_investments'] = Investment.objects.using('default').filter(is_active=True).count()
        stats['audit_log_count'] = AdminAuditLog.objects.using('default').count()

        curr_rows = (
            Investment.objects.using('default')
            .filter(is_active=True)
            .values('currency')
            .annotate(total=Sum('current_value'), count=Count('id'))
            .order_by('-total')[:4]
        )
        stats['currency_totals'] = [
            {
                'currency': (r['currency'] or 'INR').upper(),
                'formatted_total': format_money(r['total'] or Decimal('0'), r['currency'] or 'INR'),
                'count': r['count'],
            }
            for r in curr_rows
        ]
        stats['available'] = True
    except DatabaseError:
        stats['available'] = False

    return stats


class ReadOnlyFinancialInlineMixin:
    """Strictly read-only TabularInline base preserving audit/security isolation."""

    extra = 0
    max_num = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
