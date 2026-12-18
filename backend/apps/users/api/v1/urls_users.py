from django.urls import path

from apps.users.api.v1.views import (
    AccountDeletionCancelView,
    AccountDeletionRequestView,
    ChangePasswordView,
    CurrentUserView,
    RevokeOtherSessionsView,
)

app_name = 'users_profile_api_v1'

urlpatterns = [
    path('me/', CurrentUserView.as_view(), name='user-me'),
    path('me/delete-request/', AccountDeletionRequestView.as_view(), name='user-delete-request'),
    path('me/cancel-deletion/', AccountDeletionCancelView.as_view(), name='user-cancel-deletion'),
    path('me/change-password/', ChangePasswordView.as_view(), name='user-change-password'),
    path('me/revoke-sessions/', RevokeOtherSessionsView.as_view(), name='user-revoke-sessions'),
]
