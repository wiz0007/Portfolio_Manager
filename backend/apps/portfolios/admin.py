"""Django Admin configuration for Portfolio records with bidirectional holding links & inlines."""
from django.contrib import admin
from django.contrib.admin.views.main import ChangeList

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin
from apps.admin_panel.admin_helpers import (
    ASSET_DETAIL_RELATIONS,
    ReadOnlyFinancialInlineMixin,
    admin_change_link,
    batch_portfolio_holdings_summary,
    format_currency_summary_lines,
    format_money,
    resolve_asset_detail_object,
    status_badge,
)
from apps.assets.models.investment import Investment
from apps.portfolios.models import Portfolio


class PortfolioEnrichedChangeList(ChangeList):
    """Attach batch-aggregated holdings counts/values per page to avoid N+1 queries."""

    def get_results(self, request):
        super().get_results(request)
        if not self.result_list:
            return
        summaries = batch_portfolio_holdings_summary([p.pk for p in self.result_list])
        for pf in self.result_list:
            pf._pm_summary = summaries.get(pf.pk, {'total': 0, 'active': 0, 'currencies': {}})


class PortfolioInvestmentInline(ReadOnlyFinancialInlineMixin, admin.TabularInline):
    """Read-only inline listing every investment holding inside this portfolio."""

    model = Investment
    fk_name = 'portfolio'
    verbose_name = 'Holding'
    verbose_name_plural = 'Portfolio Holdings (Read-Only)'
    fields = (
        'display_name',
        'category',
        'asset_type',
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
            .select_related('user', 'portfolio', *ASSET_DETAIL_RELATIONS)
        )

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


@admin.register(Portfolio)
class PortfolioAdmin(DjangoAdminReadAuditMixin, admin.ModelAdmin):
    """Read-only administrative configuration for user portfolios and their holdings."""

    list_display = (
        'name',
        'owner_link',
        'base_currency',
        'holdings_count_display',
        'holdings_value_display',
        'portfolio_status_badge',
        'created_at',
    )
    search_fields = ('name', 'user__email', 'user__full_name', 'id')
    list_filter = ('base_currency', 'is_archived', 'created_at', 'updated_at')
    ordering = ('-created_at',)
    list_select_related = ('user',)
    list_per_page = 25
    inlines = (PortfolioInvestmentInline,)

    readonly_fields = (
        'id',
        'owner_link',
        'name',
        'description',
        'base_currency',
        'portfolio_status_badge',
        'is_archived',
        'holdings_value_display',
        'created_at',
        'updated_at',
    )

    fieldsets = (
        (
            'Portfolio Identity (Read-Only)',
            {
                'fields': (
                    'id',
                    'name',
                    'owner_link',
                    'base_currency',
                    'portfolio_status_badge',
                    'holdings_value_display',
                    'description',
                )
            },
        ),
        (
            'Timestamps',
            {'fields': ('created_at', 'updated_at')},
        ),
    )

    def get_changelist(self, request, **kwargs):
        return PortfolioEnrichedChangeList

    def _get_summary(self, obj: Portfolio) -> dict:
        if obj is None or not getattr(obj, 'pk', None):
            return {'total': 0, 'active': 0, 'currencies': {}}
        cached = getattr(obj, '_pm_summary', None)
        if cached is not None:
            return cached
        cached = batch_portfolio_holdings_summary([obj.pk]).get(obj.pk, {'total': 0, 'active': 0, 'currencies': {}})
        obj._pm_summary = cached
        return cached

    @admin.display(description='Owner', ordering='user__email')
    def owner_link(self, obj: Portfolio):
        try:
            user = obj.user if obj else None
            return admin_change_link(user, label=user.full_name or user.email, subtitle=user.email) if user else 'Unavailable'
        except Exception:
            return 'Unavailable'

    @admin.display(description='Holdings (Active / Total)')
    def holdings_count_display(self, obj: Portfolio) -> str:
        s = self._get_summary(obj)
        return f"{s['active']} / {s['total']}"

    @admin.display(description='Holdings Value (Current / Initial)')
    def holdings_value_display(self, obj: Portfolio):
        s = self._get_summary(obj)
        return format_currency_summary_lines(s['currencies'], show_invested=True)

    @admin.display(description='Status', ordering='is_archived')
    def portfolio_status_badge(self, obj: Portfolio):
        if obj is None:
            return '—'
        return status_badge('Archived', 'archived') if obj.is_archived else status_badge('Active', 'active')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
