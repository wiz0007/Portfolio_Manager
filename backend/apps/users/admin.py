"""Django Admin configuration for custom email-based User and privilege isolation."""
from django.contrib import admin
from django.contrib.admin.views.main import ChangeList
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, transaction
from django.utils.html import format_html, format_html_join

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin
from apps.admin_panel.admin_helpers import (
    ASSET_DETAIL_RELATIONS,
    ReadOnlyFinancialInlineMixin,
    admin_change_link,
    admin_changelist_url,
    batch_portfolio_holdings_summary,
    batch_user_holdings_summary,
    build_user_holdings_summary_html,
    format_currency_summary_lines,
    format_money,
    resolve_asset_detail_object,
    status_badge,
)
from apps.admin_panel.services.audit_service import AdminAuditService
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
from apps.assets.models.investment import Investment
from apps.portfolios.models import Portfolio
from apps.users.models import User


class SuperuserOnlyAdminMixin:
    """Restrict access and mutation strictly to dual-authorized active superusers."""

    @staticmethod
    def _is_active_superuser(request) -> bool:
        user = getattr(request, 'user', None)
        try:
            AdminAuthorizationService.require_authorized_superuser(user)
            return True
        except (PermissionDenied, DatabaseError):
            return False

    def has_module_permission(self, request):
        return self._is_active_superuser(request)

    def has_view_permission(self, request, obj=None):
        return self._is_active_superuser(request)

    def has_add_permission(self, request):
        return self._is_active_superuser(request)

    def has_change_permission(self, request, obj=None):
        return self._is_active_superuser(request)

    def has_delete_permission(self, request, obj=None):
        return self._is_active_superuser(request)


class UserEnrichedChangeList(ChangeList):
    """Attach batch-aggregated portfolio & investment summaries per changelist page."""

    def get_results(self, request):
        super().get_results(request)
        if not self.result_list:
            return
        summaries = batch_user_holdings_summary([u.pk for u in self.result_list])
        empty = {
            'portfolios_total': 0,
            'portfolios_active': 0,
            'investments_total': 0,
            'investments_active': 0,
            'currencies': {},
        }
        for usr in self.result_list:
            usr._pm_summary = summaries.get(usr.pk, empty)


class UserPortfolioInline(ReadOnlyFinancialInlineMixin, admin.TabularInline):
    """Read-only inline listing every portfolio belonging to this user."""

    model = Portfolio
    fk_name = 'user'
    verbose_name = 'Portfolio'
    verbose_name_plural = 'User Portfolios (Read-Only)'
    fields = ('name', 'base_currency', 'holdings_summary', 'status_badge_display', 'created_at')
    readonly_fields = fields
    ordering = ('-created_at',)

    def get_formset(self, request, obj=None, **kwargs):
        if obj is not None:
            pfs = list(Portfolio.objects.using('default').filter(user=obj).values_list('pk', flat=True))
            self._pf_totals = batch_portfolio_holdings_summary(pfs)
        else:
            self._pf_totals = {}
        return super().get_formset(request, obj=obj, **kwargs)

    @admin.display(description='Holdings & Total Value')
    def holdings_summary(self, obj: Portfolio):
        if obj is None or not getattr(obj, 'pk', None):
            return '—'
        totals = getattr(self, '_pf_totals', {}).get(obj.pk)
        if totals is None:
            totals = batch_portfolio_holdings_summary([obj.pk]).get(obj.pk, {'total': 0, 'active': 0, 'currencies': {}})
        curr_html = format_currency_summary_lines(totals['currencies'], show_invested=False)
        return format_html(
            '<div>{} active / {} total</div>{}',
            totals['active'],
            totals['total'],
            curr_html,
        )

    @admin.display(description='Status')
    def status_badge_display(self, obj: Portfolio):
        if obj is None:
            return '—'
        return status_badge('Archived', 'archived') if obj.is_archived else status_badge('Active', 'active')


class UserInvestmentInline(ReadOnlyFinancialInlineMixin, admin.TabularInline):
    """Read-only inline listing all asset holdings belonging to this user."""

    model = Investment
    fk_name = 'user'
    verbose_name = 'Asset Holding'
    verbose_name_plural = 'User Asset Holdings (Read-Only)'
    fields = (
        'display_name',
        'portfolio_link',
        'category',
        'asset_detail_link',
        'initial_value_formatted',
        'current_value_formatted',
        'holding_status_badge',
    )
    readonly_fields = fields
    ordering = ('-current_value', '-created_at')

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .using('default')
            .select_related('portfolio', 'user', *ASSET_DETAIL_RELATIONS)
        )

    @admin.display(description='Portfolio')
    def portfolio_link(self, obj: Investment):
        return admin_change_link(obj.portfolio, label=obj.portfolio.name) if obj and obj.portfolio else '—'

    @admin.display(description='Asset Details')
    def asset_detail_link(self, obj: Investment):
        detail_obj, label, qty_summary = resolve_asset_detail_object(obj)
        if detail_obj is None:
            return '—'
        return admin_change_link(detail_obj, label=label, subtitle=qty_summary)

    @admin.display(description='Initial Value')
    def initial_value_formatted(self, obj: Investment) -> str:
        return format_money(obj.initial_value, obj.currency) if obj else '—'

    @admin.display(description='Current Value')
    def current_value_formatted(self, obj: Investment) -> str:
        return format_money(obj.current_value, obj.currency) if obj else '—'

    @admin.display(description='Status')
    def holding_status_badge(self, obj: Investment):
        if obj is None:
            return '—'
        if not obj.is_active:
            return status_badge('Closed', 'closed')
        if not obj.is_visible:
            return status_badge('Hidden', 'hidden')
        return status_badge('Active', 'active')


@admin.register(User)
class CustomUserAdmin(DjangoAdminReadAuditMixin, admin.ModelAdmin):
    """Read-only administrative view for custom email-based User records and their holdings."""

    list_display = (
        'email',
        'full_name',
        'account_badges',
        'portfolios_link',
        'investments_link',
        'holdings_value_display',
        'last_activity_at',
        'date_joined',
    )
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'is_demo', 'date_joined')
    search_fields = ('email', 'full_name', 'id')
    ordering = ('-date_joined',)
    list_per_page = 25
    exclude = ('password', 'session_version')
    filter_horizontal = ('groups', 'user_permissions')
    inlines = (UserPortfolioInline, UserInvestmentInline)

    fieldsets = (
        (
            'Identity',
            {'fields': ('id', 'email', 'full_name', 'preferred_currency', 'is_demo')},
        ),
        (
            'Holdings & Asset Allocation (Read-Only)',
            {'fields': ('holdings_overview_panel',)},
        ),
        (
            'Verification & Status',
            {'fields': ('is_active', 'email_verified_at', 'last_activity_at', 'date_joined', 'updated_at', 'last_login')},
        ),
        (
            'Roles & Permissions (Read-Only)',
            {'fields': ('is_staff', 'is_superuser', 'groups', 'user_permissions')},
        ),
    )

    readonly_fields = (
        'id',
        'email',
        'full_name',
        'preferred_currency',
        'is_demo',
        'holdings_overview_panel',
        'is_active',
        'is_staff',
        'is_superuser',
        'email_verified_at',
        'last_activity_at',
        'date_joined',
        'updated_at',
        'last_login',
        'groups',
        'user_permissions',
    )

    def get_changelist(self, request, **kwargs):
        return UserEnrichedChangeList

    def _get_summary(self, obj: User) -> dict:
        if obj is None or not getattr(obj, 'pk', None):
            return {
                'portfolios_total': 0,
                'portfolios_active': 0,
                'investments_total': 0,
                'investments_active': 0,
                'currencies': {},
            }
        cached = getattr(obj, '_pm_summary', None)
        if cached is not None:
            return cached
        cached = batch_user_holdings_summary([obj.pk]).get(
            obj.pk,
            {
                'portfolios_total': 0,
                'portfolios_active': 0,
                'investments_total': 0,
                'investments_active': 0,
                'currencies': {},
            },
        )
        obj._pm_summary = cached
        return cached

    @admin.display(description='Status & Role')
    def account_badges(self, obj: User):
        if obj is None:
            return '—'
        badges = [
            ('Active', 'active') if obj.is_active else ('Inactive', 'closed'),
        ]
        if obj.email_verified_at:
            badges.append(('Verified', 'verified'))
        if obj.is_superuser:
            badges.append(('Superuser', 'super'))
        elif obj.is_staff:
            badges.append(('Staff', 'staff'))
        if obj.is_demo:
            badges.append(('Demo', 'demo'))
        return format_html_join(
            ' ',
            '<span class="pm-badge pm-badge--{}">{}</span>',
            ((tone, label) for label, tone in badges),
        )

    @admin.display(description='Portfolios')
    def portfolios_link(self, obj: User):
        if obj is None or not getattr(obj, 'pk', None):
            return '—'
        s = self._get_summary(obj)
        url = admin_changelist_url(Portfolio)
        return format_html(
            '<a class="pm-link" href="{}?user__id__exact={}">{} / {}</a>',
            url,
            obj.pk,
            s['portfolios_active'],
            s['portfolios_total'],
        )

    @admin.display(description='Investments')
    def investments_link(self, obj: User):
        if obj is None or not getattr(obj, 'pk', None):
            return '—'
        s = self._get_summary(obj)
        url = admin_changelist_url(Investment)
        return format_html(
            '<a class="pm-link" href="{}?user__id__exact={}">{} / {}</a>',
            url,
            obj.pk,
            s['investments_active'],
            s['investments_total'],
        )

    @admin.display(description='Holdings Value (Current / Initial)')
    def holdings_value_display(self, obj: User):
        s = self._get_summary(obj)
        return format_currency_summary_lines(s['currencies'], show_invested=True)

    @admin.display(description='Portfolio & Asset Summary')
    def holdings_overview_panel(self, obj: User):
        return build_user_holdings_summary_html(obj)

    def has_add_permission(self, request):
        # User and superuser creation are intentionally restricted in Sprint 1;
        # use the registration flow or `manage.py createsuperuser`.
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class SuperuserOnlyGroupAdmin(SuperuserOnlyAdminMixin, DjangoAdminReadAuditMixin, GroupAdmin):
    """Prevent ordinary staff from modifying Django Groups and audit superuser changes."""

    @staticmethod
    def _group_snapshot(group_obj: Group) -> dict:
        return {
            'name': group_obj.name,
            'permission_count': group_obj.permissions.count() if group_obj.pk else 0,
        }

    def save_model(self, request, obj, form, change):
        with transaction.atomic(using='default'):
            before = None
            if change and obj.pk:
                existing = Group.objects.using('default').filter(pk=obj.pk).first()
                if existing:
                    before = self._group_snapshot(existing)
            super().save_model(request, obj, form, change)
            after = self._group_snapshot(obj)
            action = 'ADMIN_GROUP_UPDATED' if change else 'ADMIN_GROUP_CREATED'
            changes = {'before': before, 'after': after} if (change and before is not None) else {'after': after}
            AdminAuditService.log_action(
                actor=request.user,
                action=action,
                target_type='auth.Group',
                target_id=str(obj.pk),
                changes=changes,
                reason='Django Admin Group change',
            )

    def save_related(self, request, form, formsets, change):
        instance = form.instance
        before = self._group_snapshot(instance)
        before_ids = set(instance.permissions.values_list('id', flat=True))
        with transaction.atomic(using='default'):
            super().save_related(request, form, formsets, change)
            after_ids = set(instance.permissions.values_list('id', flat=True))
            if before_ids != after_ids:
                AdminAuditService.log_action(
                    actor=request.user,
                    action='ADMIN_GROUP_UPDATED',
                    target_type='auth.Group',
                    target_id=str(instance.pk),
                    changes={'before': before, 'after': self._group_snapshot(instance)},
                    reason='Django Admin Group permissions updated',
                )

    def delete_model(self, request, obj):
        with transaction.atomic(using='default'):
            target_id = str(obj.pk)
            before = self._group_snapshot(obj)
            super().delete_model(request, obj)
            AdminAuditService.log_action(
                actor=request.user,
                action='ADMIN_GROUP_DELETED',
                target_type='auth.Group',
                target_id=target_id,
                changes={'before': before},
                reason='Django Admin Group deleted',
            )

    def delete_queryset(self, request, queryset):
        with transaction.atomic(using='default'):
            snapshots = [(str(obj.pk), self._group_snapshot(obj)) for obj in queryset]
            super().delete_queryset(request, queryset)
            for target_id, before in snapshots:
                AdminAuditService.log_action(
                    actor=request.user,
                    action='ADMIN_GROUP_DELETED',
                    target_type='auth.Group',
                    target_id=target_id,
                    changes={'before': before},
                    reason='Django Admin Groups bulk deleted',
                )


class SuperuserOnlyPermissionAdmin(SuperuserOnlyAdminMixin, DjangoAdminReadAuditMixin, admin.ModelAdmin):
    """Restrict Permission inspection/management strictly to authorized superusers with audit logging."""

    list_display = ('name', 'content_type', 'codename')
    search_fields = ('name', 'codename')
    list_filter = ('content_type',)
    ordering = ('content_type__app_label', 'codename')
    list_per_page = 25

    @staticmethod
    def _perm_snapshot(perm_obj: Permission) -> dict:
        return {
            'name': perm_obj.name,
            'codename': perm_obj.codename,
            'app_label': perm_obj.content_type.app_label if perm_obj.content_type_id else '',
        }

    def save_model(self, request, obj, form, change):
        with transaction.atomic(using='default'):
            before = None
            if change and obj.pk:
                existing = Permission.objects.using('default').select_related('content_type').filter(pk=obj.pk).first()
                if existing:
                    before = self._perm_snapshot(existing)
            super().save_model(request, obj, form, change)
            after = self._perm_snapshot(obj)
            action = 'ADMIN_PERMISSION_UPDATED' if change else 'ADMIN_PERMISSION_CREATED'
            changes = {'before': before, 'after': after} if (change and before is not None) else {'after': after}
            AdminAuditService.log_action(
                actor=request.user,
                action=action,
                target_type='auth.Permission',
                target_id=str(obj.pk),
                changes=changes,
                reason='Django Admin Permission change',
            )

    def delete_model(self, request, obj):
        with transaction.atomic(using='default'):
            target_id = str(obj.pk)
            before = self._perm_snapshot(obj)
            super().delete_model(request, obj)
            AdminAuditService.log_action(
                actor=request.user,
                action='ADMIN_PERMISSION_DELETED',
                target_type='auth.Permission',
                target_id=target_id,
                changes={'before': before},
                reason='Django Admin Permission deleted',
            )

    def delete_queryset(self, request, queryset):
        with transaction.atomic(using='default'):
            snapshots = [
                (str(obj.pk), self._perm_snapshot(obj))
                for obj in queryset.select_related('content_type')
            ]
            super().delete_queryset(request, queryset)
            for target_id, before in snapshots:
                AdminAuditService.log_action(
                    actor=request.user,
                    action='ADMIN_PERMISSION_DELETED',
                    target_type='auth.Permission',
                    target_id=target_id,
                    changes={'before': before},
                    reason='Django Admin Permissions bulk deleted',
                )


try:
    admin.site.unregister(Group)
except admin.sites.NotRegistered:
    pass

admin.site.register(Group, SuperuserOnlyGroupAdmin)

if not admin.site.is_registered(Permission):
    admin.site.register(Permission, SuperuserOnlyPermissionAdmin)
