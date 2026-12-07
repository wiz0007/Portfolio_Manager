from django.urls import path

from apps.admin_panel.api.v1.views import (
    AdminMeView,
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
]
