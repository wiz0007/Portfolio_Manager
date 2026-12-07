from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.admin_panel.views_admin_auth import ThrottledAdminLoginView
from core.health import HealthCheckView, HealthObservabilityView

urlpatterns = [
    path('admin/login/', ThrottledAdminLoginView.as_view(), name='throttled-admin-login'),
    path('admin/', admin.site.urls),

    # Health Check API v1
    path('api/v1/health/', HealthCheckView.as_view(), name='health-check'),
    path('api/v1/health/observability/', HealthObservabilityView.as_view(), name='health-observability'),

    # Authentication & User Profile API v1
    path('api/v1/auth/', include('apps.users.api.v1.urls')),
    path('api/v1/users/', include('apps.users.api.v1.urls_users')),
    path('api/v1/admin/', include('apps.admin_panel.api.v1.urls')),

    # Dashboard API v1
    path('api/v1/dashboard/', include('apps.dashboard.api.v1.urls')),

    # Portfolios API v1
    path('api/v1/portfolios/', include('apps.portfolios.api.v1.urls')),

    # Assets & Investments API v1
    path('api/v1/', include('apps.assets.api.v1.urls')),

    # Market Data & Instruments API v1
    path('api/v1/', include('apps.market_data.api.v1.urls')),

    # Valuation & Projection Engine API v1
    path('api/v1/', include('apps.valuation.api.v1.urls')),

    # Watchlists API v1
    path('api/v1/watchlist/', include('apps.watchlists.api.v1.urls')),
    path('api/v1/watchlists/', include('apps.watchlists.api.v1.urls')),

    # Analytics & Performance API v1
    path('api/v1/analytics/', include('apps.analytics.api.v1.urls')),

    # Notifications API v1
    path('api/v1/notifications/', include('apps.notifications.api.v1.urls')),

    # AI Insights & Explanations API v1
    path('api/v1/ai/', include('apps.ai_insights.api.v1.urls')),

    # OpenAPI Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]
