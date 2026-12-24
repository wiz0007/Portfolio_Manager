"""Shared read-access audit mixin and identifier masking utilities for Django Admin."""
from django.core.exceptions import PermissionDenied

from apps.admin_panel.masking import mask_identifier  # noqa: F401
from apps.admin_panel.services.audit_service import AdminAuditService


class DjangoAdminReadAuditMixin:
    """Fail-closed read-access audit hook for Django Admin list and detail views."""

    audit_list_action = 'DJANGO_ADMIN_LIST_VIEWED'
    audit_detail_action = 'DJANGO_ADMIN_RECORD_VIEWED'

    def changelist_view(self, request, extra_context=None):
        if request.method in ('GET', 'HEAD'):
            if not self.has_view_or_change_permission(request):
                raise PermissionDenied
            AdminAuditService.log_read_access(
                actor=request.user,
                action=self.audit_list_action,
                target_type=self.model._meta.label,
                target_id='COLLECTION',
                surface='DJANGO_ADMIN',
                metadata={'has_search': bool(request.GET.get('q'))},
            )
        return super().changelist_view(request, extra_context=extra_context)

    def change_view(self, request, object_id, form_url='', extra_context=None):
        if request.method in ('GET', 'HEAD'):
            if not self.has_view_or_change_permission(request):
                raise PermissionDenied
            AdminAuditService.log_read_access(
                actor=request.user,
                action=self.audit_detail_action,
                target_type=self.model._meta.label,
                target_id=str(object_id)[:128],
                surface='DJANGO_ADMIN',
            )
        return super().change_view(request, object_id, form_url=form_url, extra_context=extra_context)
