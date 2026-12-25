from django.apps import AppConfig


class AdminPanelConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.admin_panel'
    verbose_name = 'Admin Panel & Audit'

    def ready(self):
        from django.conf import settings
        from django.contrib import admin
        from django.urls import NoReverseMatch

        admin.site.site_header = 'Portfolio Manager Admin'
        admin.site.site_title = 'Portfolio Manager Admin'
        admin.site.index_title = 'Platform Administration & Holdings Explorer'

        if not getattr(admin.site, '_dual_source_wrapped', False):
            def _dual_source_has_permission(request):
                from apps.admin_panel.services.authorization_service import (
                    AdminAuthorizationService,
                )

                allowed, _ = AdminAuthorizationService.authorize_admin(getattr(request, 'user', None))
                return allowed

            admin.site.has_permission = _dual_source_has_permission
            admin.site._dual_source_wrapped = True

        if not getattr(admin.site, '_pm_index_wrapped', False):
            _orig_index = admin.site.index

            def _build_quick_links(request):
                from apps.admin_panel.admin_helpers import admin_changelist_url
                from apps.admin_panel.models import AdminAuditLog
                from apps.assets.models.details import (
                    BondDetail,
                    CashAccountDetail,
                    CryptoDetail,
                    DepositDetail,
                    EquityDetail,
                    GoldDetail,
                    MutualFundDetail,
                    RealEstateDetail,
                )
                from apps.assets.models.investment import Investment
                from apps.portfolios.models import Portfolio
                from apps.users.models import User

                targets = [
                    ('Users & Holdings', User, 'Inspect each user and everything they hold'),
                    ('Portfolios', Portfolio, 'View portfolios and member assets'),
                    ('All Investments', Investment, 'Cross-user holdings with asset links'),
                    ('Crypto Holdings', CryptoDetail, 'Tokens, quantities, and owners'),
                    ('Equity Holdings', EquityDetail, 'Shares, tickers, and owners'),
                    ('Mutual Funds', MutualFundDetail, 'Schemes, units, and owners'),
                    ('Bonds', BondDetail, 'Fixed income bonds and holders'),
                    ('Deposits', DepositDetail, 'FDs / RDs and account owners'),
                    ('Cash Accounts', CashAccountDetail, 'Bank balances and owners'),
                    ('Gold & Precious Metals', GoldDetail, 'Gold weight, type, and owners'),
                    ('Real Estate', RealEstateDetail, 'Properties and owners'),
                    ('Audit Logs', AdminAuditLog, 'Immutable admin security trail'),
                ]
                links = []
                for label, model_cls, desc in targets:
                    model_admin = admin.site._registry.get(model_cls)
                    if model_admin and not model_admin.has_view_or_change_permission(request):
                        continue
                    try:
                        url = admin_changelist_url(model_cls)
                    except NoReverseMatch:
                        continue
                    links.append({'label': label, 'url': url, 'description': desc})
                return links

            def _pm_index(request, extra_context=None):
                from apps.admin_panel.admin_helpers import build_django_admin_overview_stats

                merged = dict(extra_context or {})
                frontend_base = (getattr(settings, 'FRONTEND_BASE_URL', '') or '').strip().rstrip('/')
                merged.setdefault('pm_overview', build_django_admin_overview_stats())
                merged.setdefault('pm_quick_links', _build_quick_links(request))
                merged.setdefault(
                    'pm_react_admin_url',
                    f"{frontend_base}/admin-panel/dashboard" if frontend_base else '',
                )
                return _orig_index(request, extra_context=merged)

            admin.site.index = _pm_index
            admin.site._pm_index_wrapped = True
