from django.urls import path

from apps.analytics.api.v1.views import (
    BenchmarkListView,
    InvestmentPerformanceView,
    PortfolioAllocationView,
    PortfolioBenchmarkComparisonView,
    PortfolioPerformanceView,
    UserAnalyticsOverviewView,
)

app_name = 'analytics_api_v1'

urlpatterns = [
    path('overview/', UserAnalyticsOverviewView.as_view(), name='analytics-overview'),
    path('allocation/', PortfolioAllocationView.as_view(), name='analytics-allocation-overview'),
    path('investments/<uuid:pk>/performance/', InvestmentPerformanceView.as_view(), name='investment-performance'),
    path('portfolios/<uuid:pk>/performance/', PortfolioPerformanceView.as_view(), name='portfolio-performance'),
    path('portfolios/<uuid:pk>/allocation/', PortfolioAllocationView.as_view(), name='portfolio-allocation'),
    path('portfolios/<uuid:pk>/benchmark-comparison/', PortfolioBenchmarkComparisonView.as_view(), name='portfolio-benchmark-comparison'),
    path('benchmarks/', BenchmarkListView.as_view(), name='benchmark-list'),
]
