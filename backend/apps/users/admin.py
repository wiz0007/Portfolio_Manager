"""Django Admin configuration for custom email-based User and privilege isolation."""
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, transaction

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin
from apps.admin_panel.services.audit_service import AdminAuditService
from apps.admin_panel.services.authorization_service import AdminAuthorizationService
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
