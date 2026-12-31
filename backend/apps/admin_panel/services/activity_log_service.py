"""
Administrative platform activity log and user inactivity tracking service.

Aggregates user presence milestones, portfolio creations, investment lifecycle events,
and immutable admin security audits on the operational ('default') database.
Computes user inactivity periods strictly when elapsed inactivity exceeds the configured
threshold (30 days by default).
"""
import uuid
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from typing import Any, Dict, List, Optional, Tuple

from django.core.exceptions import ValidationError
from django.db.models import Count, Max, Min
from django.utils import timezone

from apps.admin_panel.models import AdminAuditLog
from apps.admin_panel.services.user_management_service import (
    AdminUserManagementService,
    compute_account_duration_label,
)
from apps.assets.models.investment import Investment
from apps.portfolios.models import Portfolio
from apps.users.models import User

DEFAULT_INACTIVITY_THRESHOLD_DAYS = 30
MAX_INACTIVITY_THRESHOLD_DAYS = 3650
DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100

ALLOWED_EVENT_TYPES = frozenset(
    {
        'ALL',
        'PORTFOLIO_CREATED',
        'USER_REGISTERED',
        'USER_VERIFIED',
        'USER_LOGIN',
        'USER_LAST_ACTIVE',
        'USER_INACTIVE_ALERT',
        'INVESTMENT_CREATED',
        'INVESTMENT_CLOSED',
        'ADMIN_AUDIT',
    }
)

ALLOWED_DEMO_MODES = frozenset({'ALL', 'GENUINE', 'DEMO'})

ALLOWED_INACTIVITY_ORDERINGS = frozenset(
    {
        'most_inactive',
        'least_inactive',
        '-date_joined',
        'date_joined',
        'full_name',
        '-last_seen_at',
    }
)


def parse_date_filter(raw_value: Any, field_name: str) -> Optional[date]:
    """Parse an optional YYYY-MM-DD date string or raise ValidationError."""
    if raw_value in (None, ''):
        return None
    if isinstance(raw_value, datetime):
        return raw_value.date()
    if isinstance(raw_value, date):
        return raw_value
    raw_str = str(raw_value).strip()
    if not raw_str:
        return None
    try:
        return date.fromisoformat(raw_str)
    except ValueError as exc:
        raise ValidationError({field_name: f"Invalid date '{raw_str}'. Expected YYYY-MM-DD format."}) from exc


def parse_positive_int(
    raw_value: Any,
    *,
    field_name: str,
    default: int,
    min_value: int,
    max_value: int,
) -> int:
    """Parse a bounded positive integer query parameter."""
    if raw_value in (None, ''):
        return default
    try:
        parsed = int(str(raw_value).strip())
    except (ValueError, TypeError) as exc:
        raise ValidationError({field_name: f'{field_name} must be an integer.'}) from exc
    if parsed < min_value or parsed > max_value:
        raise ValidationError(
            {field_name: f'{field_name} must be between {min_value} and {max_value}.'}
        )
    return parsed


def parse_bool_flag(raw_value: Any, *, field_name: str, default: bool = False) -> bool:
    """Parse an optional boolean query parameter strictly."""
    if raw_value in (None, ''):
        return default
    if isinstance(raw_value, bool):
        return raw_value
    normalized = str(raw_value).strip().lower()
    if normalized in ('true', '1', 'yes'):
        return True
    if normalized in ('false', '0', 'no'):
        return False
    raise ValidationError({field_name: f"Invalid boolean value '{raw_value}' for {field_name}."})


def format_inactivity_period_label(inactive_days: int) -> str:
    """Format a human-readable inactivity duration label."""
    if inactive_days == 1:
        return '1 day inactive'
    return f'{inactive_days} days inactive'


def resolve_user_presence(
    user: User,
    *,
    as_of: Optional[datetime] = None,
    threshold_days: int = DEFAULT_INACTIVITY_THRESHOLD_DAYS,
) -> Dict[str, Any]:
    """
    Compute a user's effective last-seen timestamp and inactivity status.

    The inactivity period is populated strictly when elapsed inactivity days exceed
    `threshold_days` (default 30 days). Users active within the threshold receive
    `is_inactive_alert=False` and `None` for inactivity period fields.
    """
    now = as_of or timezone.now()
    last_activity = user.last_activity_at
    last_login = user.last_login

    if last_activity and last_login:
        if last_activity >= last_login:
            last_seen = last_activity
            source = 'ACTIVITY'
        else:
            last_seen = last_login
            source = 'LOGIN'
    elif last_activity:
        last_seen = last_activity
        source = 'ACTIVITY'
    elif last_login:
        last_seen = last_login
        source = 'LOGIN'
    else:
        last_seen = user.date_joined
        source = 'REGISTERED_ONLY'

    if last_seen is not None:
        if timezone.is_naive(last_seen):
            last_seen = timezone.make_aware(last_seen, dt_timezone.utc)
        elapsed_days = max((now - last_seen).days, 0)
    else:
        elapsed_days = 0

    is_inactive_alert = elapsed_days > threshold_days
    return {
        'last_seen_at': last_seen,
        'last_seen_iso': last_seen.isoformat() if last_seen else None,
        'activity_source': source,
        'elapsed_days': elapsed_days,
        'inactivity_threshold_days': threshold_days,
        'is_inactive_alert': is_inactive_alert,
        'inactivity_period_days': elapsed_days if is_inactive_alert else None,
        'inactivity_period_label': (
            format_inactivity_period_label(elapsed_days) if is_inactive_alert else None
        ),
    }


def _serialize_user_ref(user: User) -> Dict[str, Any]:
    return {
        'id': str(user.id),
        'full_name': user.full_name,
        'email': user.email,
        'is_active': user.is_active,
        'is_demo': user.is_demo,
        'is_staff': user.is_staff,
        'is_email_verified': user.is_email_verified,
    }


def _serialize_inactivity_meta(presence: Dict[str, Any]) -> Dict[str, Any]:
    return {
        'is_inactive_alert': presence['is_inactive_alert'],
        'inactivity_period_days': presence['inactivity_period_days'],
        'inactivity_period_label': presence['inactivity_period_label'],
        'inactivity_threshold_days': presence['inactivity_threshold_days'],
        'last_seen_at': presence['last_seen_iso'],
        'activity_source': presence['activity_source'],
    }


def _matches_search(search_lower: str, *parts: Optional[str]) -> bool:
    if not search_lower:
        return True
    for part in parts:
        if part and search_lower in str(part).lower():
            return True
    return False


def _paginate_items(
    items: List[Dict[str, Any]],
    *,
    page: int,
    page_size: int,
) -> Tuple[List[Dict[str, Any]], int, int]:
    total_count = len(items)
    total_pages = max((total_count + page_size - 1) // page_size, 1)
    start = (page - 1) * page_size
    end = start + page_size
    return items[start:end], total_count, total_pages


class AdminActivityLogService:
    """Builds filtered, paginated platform activity timelines and inactivity reports."""

    @staticmethod
    def _validate_demo_mode(raw_demo_mode: Any) -> str:
        mode = str(raw_demo_mode or 'ALL').strip().upper()
        if mode not in ALLOWED_DEMO_MODES:
            raise ValidationError({'demo_mode': f"Unsupported demo_mode '{mode}'."})
        return mode

    @staticmethod
    def _parse_optional_uuid(raw_id: Any, field_name: str) -> Optional[uuid.UUID]:
        if raw_id in (None, ''):
            return None
        try:
            return AdminUserManagementService.parse_uuid_or_raise(str(raw_id))
        except ValidationError as exc:
            raise ValidationError({field_name: f'Invalid UUID for {field_name}.'}) from exc

    @staticmethod
    def _load_scoped_users(
        *,
        demo_mode: str,
        user_uuid: Optional[uuid.UUID] = None,
        portfolio_uuid: Optional[uuid.UUID] = None,
    ):
        qs = User.objects.using('default')
        if demo_mode == 'GENUINE':
            qs = qs.filter(is_demo=False)
        elif demo_mode == 'DEMO':
            qs = qs.filter(is_demo=True)

        if user_uuid is not None:
            qs = qs.filter(pk=user_uuid)
        elif portfolio_uuid is not None:
            owner_id = (
                Portfolio.objects.using('default')
                .filter(pk=portfolio_uuid)
                .values_list('user_id', flat=True)
                .first()
            )
            if owner_id is None:
                return qs.none()
            qs = qs.filter(pk=owner_id)
        return qs

    @classmethod
    def get_activity_logs(cls, params: Dict[str, Any]) -> Dict[str, Any]:
        search = AdminUserManagementService.validate_search_term(params.get('search'))
        search_lower = search.lower()

        raw_event_type = str(params.get('event_type') or 'ALL').strip().upper()
        if raw_event_type not in ALLOWED_EVENT_TYPES:
            raise ValidationError({'event_type': f"Unsupported event_type '{raw_event_type}'."})

        demo_mode = cls._validate_demo_mode(params.get('demo_mode'))
        user_uuid = cls._parse_optional_uuid(params.get('user_id'), 'user_id')
        portfolio_uuid = cls._parse_optional_uuid(params.get('portfolio_id'), 'portfolio_id')
        threshold_days = parse_positive_int(
            params.get('min_inactivity_days'),
            field_name='min_inactivity_days',
            default=DEFAULT_INACTIVITY_THRESHOLD_DAYS,
            min_value=1,
            max_value=MAX_INACTIVITY_THRESHOLD_DAYS,
        )
        include_read_logs = parse_bool_flag(
            params.get('include_read_logs'),
            field_name='include_read_logs',
            default=False,
        )
        date_from = parse_date_filter(params.get('date_from'), 'date_from')
        date_to = parse_date_filter(params.get('date_to'), 'date_to')
        if date_from and date_to and date_from > date_to:
            raise ValidationError({'date_range': 'date_from must be on or before date_to.'})

        page = parse_positive_int(
            params.get('page'), field_name='page', default=1, min_value=1, max_value=10000
        )
        page_size = parse_positive_int(
            params.get('page_size'),
            field_name='page_size',
            default=DEFAULT_PAGE_SIZE,
            min_value=1,
            max_value=MAX_PAGE_SIZE,
        )

        now = timezone.now()
        users = list(
            cls._load_scoped_users(
                demo_mode=demo_mode,
                user_uuid=user_uuid,
                portfolio_uuid=portfolio_uuid,
            )
        )
        user_map: Dict[uuid.UUID, Tuple[User, Dict[str, Any]]] = {
            u.id: (u, resolve_user_presence(u, as_of=now, threshold_days=threshold_days))
            for u in users
        }

        inactive_over_threshold_count = sum(
            1 for _, presence in user_map.values() if presence['is_inactive_alert']
        )
        recent_cutoff = now - timedelta(days=7)
        active_last_7d_count = sum(
            1
            for _, presence in user_map.values()
            if presence['last_seen_at'] is not None and presence['last_seen_at'] >= recent_cutoff
        )

        portfolios_qs = Portfolio.objects.using('default').select_related('user')
        if demo_mode == 'GENUINE':
            portfolios_qs = portfolios_qs.filter(user__is_demo=False)
        elif demo_mode == 'DEMO':
            portfolios_qs = portfolios_qs.filter(user__is_demo=True)
        if user_uuid is not None:
            portfolios_qs = portfolios_qs.filter(user_id=user_uuid)
        if portfolio_uuid is not None:
            portfolios_qs = portfolios_qs.filter(pk=portfolio_uuid)
        portfolios_created_total = portfolios_qs.count()

        want_all = raw_event_type == 'ALL'
        events: List[Dict[str, Any]] = []

        def _append_event(
            *,
            event_id: str,
            event_type: str,
            category: str,
            severity: str,
            occurred_at: Optional[datetime],
            title: str,
            description: str,
            user_obj: Optional[User] = None,
            presence: Optional[Dict[str, Any]] = None,
            portfolio_info: Optional[Dict[str, Any]] = None,
            investment_info: Optional[Dict[str, Any]] = None,
            metadata: Optional[Dict[str, Any]] = None,
            search_haystack: Tuple[Optional[str], ...] = (),
        ) -> None:
            if occurred_at is None:
                return
            ts = (
                timezone.make_aware(occurred_at, dt_timezone.utc)
                if timezone.is_naive(occurred_at)
                else occurred_at
            )
            ev_date = timezone.localtime(ts, dt_timezone.utc).date() if ts.tzinfo else ts.date()
            if date_from and ev_date < date_from:
                return
            if date_to and ev_date > date_to:
                return
            if search_lower and not _matches_search(
                search_lower,
                title,
                description,
                user_obj.full_name if user_obj else None,
                user_obj.email if user_obj else None,
                portfolio_info.get('name') if portfolio_info else None,
                investment_info.get('display_name') if investment_info else None,
                *search_haystack,
            ):
                return

            events.append(
                {
                    'id': event_id,
                    'event_type': event_type,
                    'category': category,
                    'severity': severity,
                    'occurred_at': ts.isoformat(),
                    '_sort_ts': ts.timestamp(),
                    'title': title,
                    'description': description,
                    'user': _serialize_user_ref(user_obj) if user_obj else None,
                    'user_inactivity': _serialize_inactivity_meta(presence) if presence else None,
                    'portfolio': portfolio_info,
                    'investment': investment_info,
                    'metadata': metadata or {},
                }
            )

        # 1. User lifecycle & presence events (plus >30d inactivity alert strictly when exceeded)
        user_event_types = {
            'USER_REGISTERED',
            'USER_VERIFIED',
            'USER_LOGIN',
            'USER_LAST_ACTIVE',
            'USER_INACTIVE_ALERT',
        }
        if (want_all or raw_event_type in user_event_types) and portfolio_uuid is None:
            for u, presence in user_map.values():
                user_label = u.full_name or u.email
                if want_all or raw_event_type == 'USER_REGISTERED':
                    _append_event(
                        event_id=f'user-reg-{u.id}',
                        event_type='USER_REGISTERED',
                        category='USER_PRESENCE',
                        severity='INFO',
                        occurred_at=u.date_joined,
                        title='User joined platform',
                        description=f"{user_label} registered ({'Demo' if u.is_demo else 'Genuine'} account).",
                        user_obj=u,
                        presence=presence,
                        metadata={'account_tenure': compute_account_duration_label(u.date_joined, now)},
                    )
                if u.email_verified_at and (want_all or raw_event_type == 'USER_VERIFIED'):
                    _append_event(
                        event_id=f'user-ver-{u.id}',
                        event_type='USER_VERIFIED',
                        category='USER_PRESENCE',
                        severity='SUCCESS',
                        occurred_at=u.email_verified_at,
                        title='Email verified',
                        description=f'{user_label} completed email verification.',
                        user_obj=u,
                        presence=presence,
                    )
                if u.last_login and (want_all or raw_event_type == 'USER_LOGIN'):
                    _append_event(
                        event_id=f'user-login-{u.id}',
                        event_type='USER_LOGIN',
                        category='USER_PRESENCE',
                        severity='INFO',
                        occurred_at=u.last_login,
                        title='User signed in',
                        description=f'Latest recorded sign-in for {user_label}.',
                        user_obj=u,
                        presence=presence,
                    )
                if u.last_activity_at and (want_all or raw_event_type == 'USER_LAST_ACTIVE'):
                    distinct_from_login = (
                        u.last_login is None
                        or abs((u.last_activity_at - u.last_login).total_seconds()) > 60
                    )
                    if distinct_from_login or raw_event_type == 'USER_LAST_ACTIVE':
                        _append_event(
                            event_id=f'user-active-{u.id}',
                            event_type='USER_LAST_ACTIVE',
                            category='USER_PRESENCE',
                            severity='INFO',
                            occurred_at=u.last_activity_at,
                            title='User active session',
                            description=f'Latest platform activity tracked for {user_label}.',
                            user_obj=u,
                            presence=presence,
                        )
                if presence['is_inactive_alert'] and (want_all or raw_event_type == 'USER_INACTIVE_ALERT'):
                    threshold_crossed_at = presence['last_seen_at'] + timedelta(days=threshold_days)
                    _append_event(
                        event_id=f'user-inactive-{u.id}',
                        event_type='USER_INACTIVE_ALERT',
                        category='INACTIVITY',
                        severity='WARNING',
                        occurred_at=threshold_crossed_at,
                        title=f'Inactive over {threshold_days} days',
                        description=(
                            f"{user_label} has been inactive for {presence['inactivity_period_days']} days "
                            f"(last seen via {presence['activity_source'].lower().replace('_', ' ')})."
                        ),
                        user_obj=u,
                        presence=presence,
                        metadata={
                            'inactivity_period_days': presence['inactivity_period_days'],
                            'inactivity_period_label': presence['inactivity_period_label'],
                            'last_seen_at': presence['last_seen_iso'],
                            'activity_source': presence['activity_source'],
                        },
                    )

        # 2. Portfolio creation events
        if want_all or raw_event_type == 'PORTFOLIO_CREATED':
            for p in portfolios_qs:
                owner_pair = user_map.get(p.user_id)
                owner = owner_pair[0] if owner_pair else p.user
                presence = owner_pair[1] if owner_pair else resolve_user_presence(
                    p.user, as_of=now, threshold_days=threshold_days
                )
                status_tag = 'Archived' if p.is_archived else 'Active'
                _append_event(
                    event_id=f'portfolio-created-{p.id}',
                    event_type='PORTFOLIO_CREATED',
                    category='PORTFOLIO',
                    severity='INFO',
                    occurred_at=p.created_at,
                    title='Portfolio created',
                    description=(
                        f"Portfolio '{p.name}' ({p.base_currency}, {status_tag}) created by "
                        f'{owner.full_name or owner.email}.'
                    ),
                    user_obj=owner,
                    presence=presence,
                    portfolio_info={
                        'id': str(p.id),
                        'name': p.name,
                        'base_currency': p.base_currency,
                        'is_archived': p.is_archived,
                    },
                    metadata={'base_currency': p.base_currency, 'is_archived': p.is_archived},
                )

        # 3. Investment lifecycle events
        if want_all or raw_event_type in {'INVESTMENT_CREATED', 'INVESTMENT_CLOSED'}:
            inv_qs = Investment.objects.using('default').select_related('user', 'portfolio')
            if demo_mode == 'GENUINE':
                inv_qs = inv_qs.filter(user__is_demo=False)
            elif demo_mode == 'DEMO':
                inv_qs = inv_qs.filter(user__is_demo=True)
            if user_uuid is not None:
                inv_qs = inv_qs.filter(user_id=user_uuid)
            if portfolio_uuid is not None:
                inv_qs = inv_qs.filter(portfolio_id=portfolio_uuid)

            for inv in inv_qs:
                owner_pair = user_map.get(inv.user_id)
                owner = owner_pair[0] if owner_pair else inv.user
                presence = owner_pair[1] if owner_pair else resolve_user_presence(
                    inv.user, as_of=now, threshold_days=threshold_days
                )
                p_info = {
                    'id': str(inv.portfolio.id),
                    'name': inv.portfolio.name,
                    'base_currency': inv.portfolio.base_currency,
                    'is_archived': inv.portfolio.is_archived,
                }
                i_info = {
                    'id': str(inv.id),
                    'display_name': inv.display_name,
                    'category': inv.category,
                    'asset_type': inv.asset_type,
                    'currency': inv.currency,
                    'is_active': inv.is_active,
                }
                if want_all or raw_event_type == 'INVESTMENT_CREATED':
                    _append_event(
                        event_id=f'inv-created-{inv.id}',
                        event_type='INVESTMENT_CREATED',
                        category='INVESTMENT',
                        severity='INFO',
                        occurred_at=inv.created_at,
                        title='Investment recorded',
                        description=(
                            f"Holding '{inv.display_name}' ({inv.category}) added to portfolio '{inv.portfolio.name}'."
                        ),
                        user_obj=owner,
                        presence=presence,
                        portfolio_info=p_info,
                        investment_info=i_info,
                        search_haystack=(inv.category, inv.asset_type),
                    )
                if not inv.is_active and inv.closed_date and (want_all or raw_event_type == 'INVESTMENT_CLOSED'):
                    closed_dt = datetime.combine(inv.closed_date, time.min, tzinfo=dt_timezone.utc)
                    _append_event(
                        event_id=f'inv-closed-{inv.id}',
                        event_type='INVESTMENT_CLOSED',
                        category='INVESTMENT',
                        severity='WARNING',
                        occurred_at=closed_dt,
                        title='Investment closed',
                        description=(
                            f"Holding '{inv.display_name}' in portfolio '{inv.portfolio.name}' marked closed."
                        ),
                        user_obj=owner,
                        presence=presence,
                        portfolio_info=p_info,
                        investment_info=i_info,
                        search_haystack=(inv.category, inv.closure_reason),
                    )

        # 4. Immutable admin & security audit logs
        if (want_all or raw_event_type == 'ADMIN_AUDIT') and portfolio_uuid is None:
            if demo_mode != 'DEMO':
                audit_qs = AdminAuditLog.objects.using('default').select_related('actor').order_by('-created_at')
                if not include_read_logs and raw_event_type != 'ADMIN_AUDIT':
                    audit_qs = audit_qs.exclude(action__endswith='_VIEWED')
                if user_uuid is not None:
                    audit_qs = audit_qs.filter(target_id=str(user_uuid))

                for log in audit_qs[:500]:
                    actor_name = (
                        (log.actor.full_name or log.actor.email)
                        if log.actor
                        else 'System'
                    )
                    severity = 'INFO' if log.action.endswith('_VIEWED') else 'SECURITY'
                    _append_event(
                        event_id=f'audit-{log.id}',
                        event_type='ADMIN_AUDIT',
                        category='SECURITY',
                        severity=severity,
                        occurred_at=log.created_at,
                        title=log.action.replace('_', ' ').title(),
                        description=(
                            f'{actor_name} executed {log.action} on {log.target_type} ({log.target_id}).'
                        ),
                        user_obj=log.actor,
                        metadata={
                            'action': log.action,
                            'actor_type': log.actor_type,
                            'target_type': log.target_type,
                            'target_id': log.target_id,
                            'reason': log.reason,
                            'changes': log.changes,
                        },
                        search_haystack=(log.action, log.target_type, log.target_id, log.reason),
                    )

        events.sort(key=lambda item: (item['_sort_ts'], item['id']), reverse=True)
        page_rows, total_count, total_pages = _paginate_items(events, page=page, page_size=page_size)
        for row in page_rows:
            row.pop('_sort_ts', None)

        return {
            'count': total_count,
            'next': page + 1 if page < total_pages else None,
            'previous': page - 1 if page > 1 else None,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'summary': {
                'total_events': total_count,
                'users_in_scope': len(user_map),
                'inactive_over_threshold_count': inactive_over_threshold_count,
                'active_last_7d_count': active_last_7d_count,
                'portfolios_created_total': portfolios_created_total,
                'min_inactivity_days': threshold_days,
                'include_read_logs': include_read_logs,
            },
            'results': page_rows,
        }

    @classmethod
    def get_user_inactivity_report(cls, params: Dict[str, Any]) -> Dict[str, Any]:
        search = AdminUserManagementService.validate_search_term(params.get('search'))
        search_lower = search.lower()
        demo_mode = cls._validate_demo_mode(params.get('demo_mode'))
        threshold_days = parse_positive_int(
            params.get('min_inactivity_days'),
            field_name='min_inactivity_days',
            default=DEFAULT_INACTIVITY_THRESHOLD_DAYS,
            min_value=1,
            max_value=MAX_INACTIVITY_THRESHOLD_DAYS,
        )
        inactive_only = parse_bool_flag(
            params.get('inactive_only'),
            field_name='inactive_only',
            default=True,
        )
        ordering = str(params.get('ordering') or 'most_inactive').strip()
        if ordering not in ALLOWED_INACTIVITY_ORDERINGS:
            raise ValidationError({'ordering': f"Unsupported ordering '{ordering}'."})

        page = parse_positive_int(
            params.get('page'), field_name='page', default=1, min_value=1, max_value=10000
        )
        page_size = parse_positive_int(
            params.get('page_size'),
            field_name='page_size',
            default=DEFAULT_PAGE_SIZE,
            min_value=1,
            max_value=MAX_PAGE_SIZE,
        )

        now = timezone.now()
        users = list(cls._load_scoped_users(demo_mode=demo_mode))

        portfolio_stats = {
            row['user_id']: row
            for row in (
                Portfolio.objects.using('default')
                .values('user_id')
                .annotate(
                    portfolio_count=Count('id'),
                    earliest_portfolio_at=Min('created_at'),
                    latest_portfolio_at=Max('created_at'),
                )
            )
        }
        investment_counts = {
            row['user_id']: row['investment_count']
            for row in (
                Investment.objects.using('default')
                .values('user_id')
                .annotate(investment_count=Count('id'))
            )
        }

        evaluated_rows: List[Dict[str, Any]] = []
        inactive_over_threshold_count = 0
        active_within_threshold_count = 0

        for u in users:
            if search_lower and not _matches_search(search_lower, u.full_name, u.email):
                continue

            presence = resolve_user_presence(u, as_of=now, threshold_days=threshold_days)
            if presence['is_inactive_alert']:
                inactive_over_threshold_count += 1
            else:
                active_within_threshold_count += 1

            if inactive_only and not presence['is_inactive_alert']:
                continue

            p_stat = portfolio_stats.get(u.id, {})
            earliest_p = p_stat.get('earliest_portfolio_at')
            latest_p = p_stat.get('latest_portfolio_at')
            evaluated_rows.append(
                {
                    'user': _serialize_user_ref(u),
                    'date_joined': u.date_joined.isoformat() if u.date_joined else None,
                    'account_tenure_label': compute_account_duration_label(u.date_joined, now),
                    'email_verified_at': (
                        u.email_verified_at.isoformat() if u.email_verified_at else None
                    ),
                    'last_login': u.last_login.isoformat() if u.last_login else None,
                    'last_activity_at': (
                        u.last_activity_at.isoformat() if u.last_activity_at else None
                    ),
                    'last_seen_at': presence['last_seen_iso'],
                    'activity_source': presence['activity_source'],
                    'inactivity_threshold_days': threshold_days,
                    'is_inactive_alert': presence['is_inactive_alert'],
                    'inactivity_period_days': presence['inactivity_period_days'],
                    'inactivity_period_label': presence['inactivity_period_label'],
                    'portfolio_count': p_stat.get('portfolio_count', 0),
                    'earliest_portfolio_created_at': (
                        earliest_p.isoformat() if earliest_p else None
                    ),
                    'latest_portfolio_created_at': (
                        latest_p.isoformat() if latest_p else None
                    ),
                    'investment_count': investment_counts.get(u.id, 0),
                    '_elapsed_days': presence['elapsed_days'],
                    '_joined_ts': u.date_joined.timestamp() if u.date_joined else 0.0,
                    '_last_seen_ts': (
                        presence['last_seen_at'].timestamp()
                        if presence['last_seen_at']
                        else 0.0
                    ),
                }
            )

        if ordering == 'most_inactive':
            evaluated_rows.sort(
                key=lambda r: (r['_elapsed_days'], r['user']['email'].lower()),
                reverse=True,
            )
        elif ordering == 'least_inactive':
            evaluated_rows.sort(
                key=lambda r: (r['_elapsed_days'], r['user']['email'].lower()),
            )
        elif ordering == '-date_joined':
            evaluated_rows.sort(key=lambda r: r['_joined_ts'], reverse=True)
        elif ordering == 'date_joined':
            evaluated_rows.sort(key=lambda r: r['_joined_ts'])
        elif ordering == '-last_seen_at':
            evaluated_rows.sort(key=lambda r: r['_last_seen_ts'], reverse=True)
        elif ordering == 'full_name':
            evaluated_rows.sort(
                key=lambda r: ((r['user']['full_name'] or r['user']['email']).lower(), r['user']['email'].lower())
            )

        page_rows, total_count, total_pages = _paginate_items(
            evaluated_rows, page=page, page_size=page_size
        )
        for row in page_rows:
            row.pop('_elapsed_days', None)
            row.pop('_joined_ts', None)
            row.pop('_last_seen_ts', None)

        return {
            'count': total_count,
            'next': page + 1 if page < total_pages else None,
            'previous': page - 1 if page > 1 else None,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'summary': {
                'total_users_evaluated': inactive_over_threshold_count + active_within_threshold_count,
                'inactive_over_threshold_count': inactive_over_threshold_count,
                'active_within_threshold_count': active_within_threshold_count,
                'threshold_days': threshold_days,
                'inactive_only': inactive_only,
            },
            'results': page_rows,
        }
