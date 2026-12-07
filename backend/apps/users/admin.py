"""Django Admin configuration for custom email-based User and privilege isolation."""
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.models import Group, Permission

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin
from apps.users.models import User


class SuperuserOnlyAdminMixin:
    """Restrict access and mutation strictly to active superusers."""

    @staticmethod
    def _is_active_superuser(request) -> bool:
        user = getattr(request, 'user', None)
        return bool(user and user.is_authenticated and user.is_active and user.is_superuser)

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


@admin.register(User)
class CustomUserAdmin(DjangoAdminReadAuditMixin, admin.ModelAdmin):
    """Sprint 1 read-only administrative view for custom email-based User records."""

    list_display = (
        'email',
        'full_name',
        'is_active',
        'is_staff',
        'is_superuser',
        'is_demo',
        'email_verified_at',
        'last_activity_at',
        'date_joined',
    )
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'is_demo', 'date_joined')
    search_fields = ('email', 'full_name', 'id')
    ordering = ('-date_joined',)
    list_per_page = 25
    exclude = ('password', 'session_version')
    filter_horizontal = ('groups', 'user_permissions')

    fieldsets = (
        (
            'Identity',
            {'fields': ('id', 'email', 'full_name', 'is_demo')},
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
        'is_demo',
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

    def has_add_permission(self, request):
        # User and superuser creation are intentionally restricted in Sprint 1;
        # use the registration flow or `manage.py createsuperuser`.
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class SuperuserOnlyGroupAdmin(SuperuserOnlyAdminMixin, GroupAdmin):
    """Prevent ordinary staff from modifying Django Groups to escalate privileges."""


class SuperuserOnlyPermissionAdmin(SuperuserOnlyAdminMixin, admin.ModelAdmin):
    """Restrict Permission inspection/management strictly to active superusers."""

    list_display = ('name', 'content_type', 'codename')
    search_fields = ('name', 'codename')
    list_filter = ('content_type',)
    ordering = ('content_type__app_label', 'codename')
    list_per_page = 25


try:
    admin.site.unregister(Group)
except admin.sites.NotRegistered:
    pass

admin.site.register(Group, SuperuserOnlyGroupAdmin)

if not admin.site.is_registered(Permission):
    admin.site.register(Permission, SuperuserOnlyPermissionAdmin)
