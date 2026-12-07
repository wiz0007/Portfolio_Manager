from django.apps import AppConfig


class AdminPanelConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.admin_panel'
    verbose_name = 'Admin Panel & Audit'

    def ready(self):
        from django.contrib import admin

        if not getattr(admin.site, '_dual_source_wrapped', False):
            def _dual_source_has_permission(request):
                from apps.admin_panel.services.authorization_service import (
                    AdminAuthorizationService,
                )

                allowed, _ = AdminAuthorizationService.authorize_admin(getattr(request, 'user', None))
                return allowed

            admin.site.has_permission = _dual_source_has_permission
            admin.site._dual_source_wrapped = True
