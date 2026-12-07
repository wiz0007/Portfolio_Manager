from django.urls import path

from apps.admin_panel.api.v1.views import AdminMeView

app_name = 'admin_panel_api_v1'

urlpatterns = [
    path('me/', AdminMeView.as_view(), name='admin-me'),
]
