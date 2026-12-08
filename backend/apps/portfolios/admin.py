"""Django Admin configuration for Portfolio records (Sprint 1 read-only)."""
from django.contrib import admin

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin
from apps.portfolios.models import Portfolio


@admin.register(Portfolio)
class PortfolioAdmin(DjangoAdminReadAuditMixin, admin.ModelAdmin):
    """Read-only Sprint 1 administrative configuration for user portfolios."""

    list_display = (
        'name',
        'owner_email',
        'base_currency',
        'is_archived',
        'created_at',
        'updated_at',
    )
    search_fields = ('name', 'user__email', 'user__full_name', 'id')
    list_filter = ('base_currency', 'is_archived', 'created_at', 'updated_at')
    ordering = ('-created_at',)
    list_select_related = ('user',)
    list_per_page = 25

    readonly_fields = (
        'id',
        'user',
        'name',
        'description',
        'base_currency',
        'is_archived',
        'created_at',
        'updated_at',
    )

    fieldsets = (
        (
            'Portfolio Identity',
            {'fields': ('id', 'name', 'user', 'base_currency', 'is_archived', 'description')},
        ),
        (
            'Timestamps',
            {'fields': ('created_at', 'updated_at')},
        ),
    )

    @admin.display(description='Owner', ordering='user__email')
    def owner_email(self, obj: Portfolio) -> str:
        try:
            return obj.user.email if obj.user else 'Unavailable'
        except Exception:
            return 'Unavailable'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
