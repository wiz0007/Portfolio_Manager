import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user():
    return User.objects.create_user(
        email='profiletest@example.com',
        password='StrongPassword123!',
        full_name='Original Name',
    )


@pytest.mark.django_db
class TestUserProfileAPI:
    def test_unauthenticated_cannot_access_profile(self, api_client):
        response = api_client.get(reverse('users_profile_api_v1:user-me'))
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_unauthenticated_cannot_patch_profile(self, api_client):
        response = api_client.patch(
            reverse('users_profile_api_v1:user-me'),
            {'full_name': 'New Name'},
            format='json',
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_authenticated_user_can_retrieve_profile(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.get(reverse('users_profile_api_v1:user-me'))
        assert response.status_code == status.HTTP_200_OK
        assert response.data['email'] == user.email
        assert response.data['full_name'] == 'Original Name'

    def test_authenticated_user_can_update_full_name(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('users_profile_api_v1:user-me'),
            {'full_name': 'Updated Name'},
            format='json',
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data['full_name'] == 'Updated Name'
        user.refresh_from_db()
        assert user.full_name == 'Updated Name'

    def test_update_profile_validation_rejects_blank(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('users_profile_api_v1:user-me'),
            {'full_name': '   '},
            format='json',
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        user.refresh_from_db()
        assert user.full_name == 'Original Name'

    def test_update_profile_validation_rejects_short_name(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('users_profile_api_v1:user-me'),
            {'full_name': 'A'},
            format='json',
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_cannot_modify_sensitive_fields_via_profile_patch(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('users_profile_api_v1:user-me'),
            {
                'full_name': 'Legit Name',
                'email': 'hacked@example.com',
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.full_name == 'Legit Name'
        assert user.email == 'profiletest@example.com'
        assert user.is_staff is False
        assert user.is_superuser is False

    def test_update_extended_profile_fields(self, api_client, user):
        api_client.force_authenticate(user=user)
        response = api_client.patch(
            reverse('users_profile_api_v1:user-me'),
            {
                'full_name': 'Priya Sharma',
                'preferred_currency': 'USD',
                'location': 'Bengaluru, India',
                'bio': 'Long-term index and dividend investor.',
            },
            format='json',
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data['preferred_currency'] == 'USD'
        assert response.data['location'] == 'Bengaluru, India'
        assert response.data['bio'] == 'Long-term index and dividend investor.'

    def test_account_deletion_requires_delete_text_and_supports_24h_undo(self, api_client, user):
        from datetime import timedelta

        from django.utils import timezone

        api_client.force_authenticate(user=user)

        # Rejects wrong confirmation text
        bad_res = api_client.post(
            reverse('users_profile_api_v1:user-delete-request'),
            {'confirmation': 'remove'},
            format='json',
        )
        assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

        # Accepts "delete" (case-insensitive) and sets 24h cooldown
        req_res = api_client.post(
            reverse('users_profile_api_v1:user-delete-request'),
            {'confirmation': 'delete'},
            format='json',
        )
        assert req_res.status_code == status.HTTP_200_OK
        assert req_res.data['deletion_scheduled_for'] is not None
        user.refresh_from_db()
        assert user.is_active is True
        delta_hours = (user.deletion_scheduled_for - user.deletion_requested_at).total_seconds() / 3600
        assert round(delta_hours) == 24

        # Cancels cleanly within 24h
        cancel_res = api_client.post(reverse('users_profile_api_v1:user-cancel-deletion'), format='json')
        assert cancel_res.status_code == status.HTTP_200_OK
        assert cancel_res.data['deletion_scheduled_for'] is None

        # Past 24h window: cancel fails and account is deactivated
        past = timezone.now() - timedelta(hours=25)
        user.deletion_requested_at = past
        user.deletion_scheduled_for = past + timedelta(hours=24)
        user.save(update_fields=['deletion_requested_at', 'deletion_scheduled_for'])

        expired_res = api_client.post(reverse('users_profile_api_v1:user-cancel-deletion'), format='json')
        assert expired_res.status_code == status.HTTP_400_BAD_REQUEST
        user.refresh_from_db()
        assert user.is_active is False

    def test_change_password_and_revoke_sessions_rotate_session_version(self, api_client, user):
        api_client.force_authenticate(user=user)
        initial_version = user.session_version

        bad_pw = api_client.post(
            reverse('users_profile_api_v1:user-change-password'),
            {
                'current_password': 'WrongPassword!',
                'new_password': 'AnotherStrongPassword123!',
                'confirm_password': 'AnotherStrongPassword123!',
            },
            format='json',
        )
        assert bad_pw.status_code == status.HTTP_400_BAD_REQUEST

        good_pw = api_client.post(
            reverse('users_profile_api_v1:user-change-password'),
            {
                'current_password': 'StrongPassword123!',
                'new_password': 'AnotherStrongPassword123!',
                'confirm_password': 'AnotherStrongPassword123!',
            },
            format='json',
        )
        assert good_pw.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password('AnotherStrongPassword123!')
        assert user.session_version == initial_version + 1

        revoke_res = api_client.post(reverse('users_profile_api_v1:user-revoke-sessions'), format='json')
        assert revoke_res.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.session_version == initial_version + 2
