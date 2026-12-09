from django.urls import path

from apps.admin_panel.api.v1.views import (
    AdminInvestmentCloseView,
    AdminInvestmentDetailView,
    AdminInvestmentHideView,
    AdminInvestmentListView,
    AdminInvestmentReopenView,
    AdminInvestmentRestoreVisibilityView,
    AdminInvestmentTransactionsView,
    AdminInvestmentValuationsView,
    AdminMeView,
    AdminPortfolioArchiveView,
    AdminPortfolioDetailView,
    AdminPortfolioInvestmentsView,
    AdminPortfolioListView,
    AdminPortfolioRestoreView,
    AdminUserActivityView,
    AdminUserDetailView,
    AdminUserInvestmentsView,
    AdminUserListView,
    AdminUserPortfoliosView,
    AdminUserStatusUpdateView,
)

app_name = 'admin_panel_api_v1'

urlpatterns = [
    path('me/', AdminMeView.as_view(), name='admin-me'),
    path('users/', AdminUserListView.as_view(), name='admin-user-list'),
    path('users/<str:user_id>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('users/<str:user_id>/portfolios/', AdminUserPortfoliosView.as_view(), name='admin-user-portfolios'),
    path('users/<str:user_id>/investments/', AdminUserInvestmentsView.as_view(), name='admin-user-investments'),
    path('users/<str:user_id>/activity/', AdminUserActivityView.as_view(), name='admin-user-activity'),
    path('users/<str:user_id>/status/', AdminUserStatusUpdateView.as_view(), name='admin-user-status'),
    path('portfolios/', AdminPortfolioListView.as_view(), name='admin-portfolio-list'),
    path('portfolios/<str:portfolio_id>/', AdminPortfolioDetailView.as_view(), name='admin-portfolio-detail'),
    path(
        'portfolios/<str:portfolio_id>/investments/',
        AdminPortfolioInvestmentsView.as_view(),
        name='admin-portfolio-investments',
    ),
    path(
        'portfolios/<str:portfolio_id>/archive/',
        AdminPortfolioArchiveView.as_view(),
        name='admin-portfolio-archive',
    ),
    path(
        'portfolios/<str:portfolio_id>/restore/',
        AdminPortfolioRestoreView.as_view(),
        name='admin-portfolio-restore',
    ),
    path('investments/', AdminInvestmentListView.as_view(), name='admin-investment-list'),
    path('investments/<str:investment_id>/', AdminInvestmentDetailView.as_view(), name='admin-investment-detail'),
    path(
        'investments/<str:investment_id>/transactions/',
        AdminInvestmentTransactionsView.as_view(),
        name='admin-investment-transactions',
    ),
    path(
        'investments/<str:investment_id>/valuations/',
        AdminInvestmentValuationsView.as_view(),
        name='admin-investment-valuations',
    ),
    path('investments/<str:investment_id>/close/', AdminInvestmentCloseView.as_view(), name='admin-investment-close'),
    path('investments/<str:investment_id>/reopen/', AdminInvestmentReopenView.as_view(), name='admin-investment-reopen'),
    path('investments/<str:investment_id>/hide/', AdminInvestmentHideView.as_view(), name='admin-investment-hide'),
    path(
        'investments/<str:investment_id>/restore-visibility/',
        AdminInvestmentRestoreVisibilityView.as_view(),
        name='admin-investment-restore-visibility',
    ),
]
