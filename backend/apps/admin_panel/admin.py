"""Read-only AdminAuditLog admin and superuser-only audited AdminEmailAllowlist admin."""
from django.contrib import admin

from apps.admin_panel.models import AdminAuditLog, AdminEmailAllowlist
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.users.admin import SuperuserOnlyAdminMixin


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(admin.ModelAdmin):
    """Strictly append-only, read-only Django Admin view for audit logs."""

    list_display = (
        'created_at',
        'actor',
        'actor_type',
        'action',
        'target_type',
        'target_id',
        'reason',
    )
    list_filter = ('actor_type', 'action', 'target_type', 'created_at')
    search_fields = ('action', 'target_type', 'target_id', 'reason', 'actor__email')
    ordering = ('-created_at',)
    list_select_related = ('actor',)
    list_per_page = 50

    readonly_fields = (
        'id',
        'actor',
        'actor_type',
        'action',
        'target_type',
        'target_id',
        'changes',
        'reason',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AdminEmailAllowlist)
class AdminEmailAllowlistAdmin(SuperuserOnlyAdminMixin, admin.ModelAdmin):
    """
    Superuser-only Django Admin configuration for Source B (DB) email allowlist.
    Every add/change/delete operation is recorded in AdminAuditLog.
    """

    list_display = (
        'normalized_email',
        'is_enabled',
        'expires_at',
        'created_by',
        'created_at',
        'updated_at',
    )
    list_filter = ('is_enabled', 'expires_at', 'created_at')
    search_fields = ('normalized_email', 'email', 'reason')
    ordering = ('normalized_email',)
    list_select_related = ('created_by',)
    readonly_fields = ('id', 'normalized_email', 'created_by', 'created_at', 'updated_at')
    list_per_page = 25

    def save_model(self, request, obj, form, change):
        if change:
            saved = AdminAllowlistService.update_entry(
                actor=request.user,
                entry_id=obj.pk,
                email=obj.email,
                is_enabled=obj.is_enabled,
                expires_at=obj.expires_at,
                clear_expiry=(obj.expires_at is None),
                reason=obj.reason,
            )
        else:
            saved = AdminAllowlistService.create_entry(
                actor=request.user,
                email=obj.email,
                is_enabled=obj.is_enabled,
                expires_at=obj.expires_at,
                reason=obj.reason or 'Managed via Django Admin',
            )
        obj.pk = saved.pk
        obj.id = saved.id
        obj.normalized_email = saved.normalized_email
        obj.created_by = saved.created_by
        obj.created_at = saved.created_at
        obj.updated_at = saved.updated_at

    def delete_model(self, request, obj):
        AdminAllowlistService.delete_entry(
            actor=request.user,
            entry_id=obj.pk,
            reason='Removed via Django Admin',
        )

    def delete_queryset(self, request, queryset):
        AdminAllowlistService.bulk_delete_entries(
            actor=request.user,
            entries=list(queryset),
            reason='Bulk removed via Django Admin',
        )
