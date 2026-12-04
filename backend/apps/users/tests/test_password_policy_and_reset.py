from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from unittest import mock

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import User
from apps.users.services.password_reset import PasswordResetService
from apps.users.validators import validate_user_password


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def active_user(db):
    return User.objects.create_user(
        email='reset_user@example.com',
        password='InitialPassword123!',
        full_name='Aarav Mehta',
    )


@pytest.mark.django_db
class TestCentralizedPasswordPolicy:
    @pytest.mark.parametrize(
        'bad_password',
        [
            'Ab1!xyz',           # < 8 chars
            'A' * 127 + '1!',    # 129 chars (> 128)
            'lowercase123!',     # missing uppercase
            'UppercaseOnly!',    # missing numeric digit
            'Uppercase1234',     # missing special character
            '123456789',         # entirely numeric
            'Password123',       # missing special + common base
            'AaravMehta1!',      # similar to full_name attribute
        ],
    )
    def test_invalid_passwords_rejected(self, active_user, bad_password):
        with pytest.raises(ValidationError):
            validate_user_password(bad_password, user=active_user)

    def test_valid_password_with_boundary_spaces_not_trimmed(self, api_client):
        spaced_password = ' ValidPass123! '
        reg_url = reverse('users_api_v1:auth-register')
        res = api_client.post(
            reg_url,
            {
                'full_name': 'Space Tester',
                'email': 'spacetester@example.com',
                'password': spaced_password,
                'password_confirmation': spaced_password,
            },
            format='json',
        )
        assert res.status_code == status.HTTP_201_CREATED

        created = User.objects.get(email='spacetester@example.com')
        assert created.check_password(spaced_password) is True
        assert created.check_password(spaced_password.strip()) is False

        # Login with exact password including spaces succeeds
        api_client.post(reverse('users_api_v1:auth-logout'))
        login_ok = api_client.post(
            reverse('users_api_v1:auth-login'),
            {'email': 'spacetester@example.com', 'password': spaced_password},
            format='json',
        )
        assert login_ok.status_code == status.HTTP_200_OK

    def test_registration_rejects_policy_violations(self, api_client):
        reg_url = reverse('users_api_v1:auth-register')
        res = api_client.post(
            reg_url,
            {
                'full_name': 'Policy Tester',
                'email': 'policy@example.com',
                'password': 'lowercaseonly123',
                'password_confirmation': 'lowercaseonly123',
            },
            format='json',
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert 'password' in res.data


@pytest.mark.django_db
class TestPasswordResetWorkflow:
    def test_forgot_password_registered_email_sends_fragment_link(self, api_client, active_user):
        mail.outbox.clear()
        url = reverse('users_api_v1:auth-password-reset')
        res = api_client.post(url, {'email': active_user.email}, format='json')

        assert res.status_code == status.HTTP_200_OK
        assert res.json()['detail'] == 'If an account exists with this email, password reset instructions have been sent.'
        assert len(mail.outbox) == 1
        sent = mail.outbox[0]
        assert active_user.email in sent.to
        assert '/reset-password#uid=' in sent.body
        assert '&token=' in sent.body
        assert '?token=' not in sent.body
        assert '30 minutes' in sent.body
        assert 'InitialPassword123!' not in sent.body

    def test_forgot_password_unregistered_email_returns_identical_response(self, api_client):
        mail.outbox.clear()
        url = reverse('users_api_v1:auth-password-reset')
        res = api_client.post(url, {'email': 'unknown_person@example.com'}, format='json')

        assert res.status_code == status.HTTP_200_OK
        assert res.json()['detail'] == 'If an account exists with this email, password reset instructions have been sent.'
        assert len(mail.outbox) == 0

    def test_forgot_password_inactive_account_does_not_send_email(self, api_client, active_user):
        active_user.is_active = False
        active_user.save(update_fields=['is_active'])
        mail.outbox.clear()

        url = reverse('users_api_v1:auth-password-reset')
        res = api_client.post(url, {'email': active_user.email}, format='json')
        assert res.status_code == status.HTTP_200_OK
        assert len(mail.outbox) == 0

    def test_confirm_reset_success_and_token_single_use(self, api_client, active_user):
        uid, token = PasswordResetService.generate_reset_credentials(active_user)
        confirm_url = reverse('users_api_v1:auth-password-reset-confirm')

        res = api_client.post(
            confirm_url,
            {
                'uid': uid,
                'token': token,
                'new_password': 'BrandNewPassword123!',
                'confirm_password': 'BrandNewPassword123!',
            },
            format='json',
        )
        assert res.status_code == status.HTTP_200_OK

        active_user.refresh_from_db()
        assert active_user.check_password('BrandNewPassword123!') is True
        assert active_user.check_password('InitialPassword123!') is False

        # Reusing the same token must fail
        reuse_res = api_client.post(
            confirm_url,
            {
                'uid': uid,
                'token': token,
                'new_password': 'AnotherPassword123!',
                'confirm_password': 'AnotherPassword123!',
            },
            format='json',
        )
        assert reuse_res.status_code == status.HTTP_400_BAD_REQUEST

        # Can log in with new password
        login_res = api_client.post(
            reverse('users_api_v1:auth-login'),
            {'email': active_user.email, 'password': 'BrandNewPassword123!'},
            format='json',
        )
        assert login_res.status_code == status.HTTP_200_OK

    def test_confirm_reset_rejects_invalid_uid_or_token(self, api_client, active_user):
        uid, token = PasswordResetService.generate_reset_credentials(active_user)
        confirm_url = reverse('users_api_v1:auth-password-reset-confirm')

        bad_token_res = api_client.post(
            confirm_url,
            {
                'uid': uid,
                'token': f'{token}tampered',
                'new_password': 'BrandNewPassword123!',
                'confirm_password': 'BrandNewPassword123!',
            },
            format='json',
        )
        assert bad_token_res.status_code == status.HTTP_400_BAD_REQUEST

        bad_uid_res = api_client.post(
            confirm_url,
            {
                'uid': 'not-valid-base64',
                'token': token,
                'new_password': 'BrandNewPassword123!',
                'confirm_password': 'BrandNewPassword123!',
            },
            format='json',
        )
        assert bad_uid_res.status_code == status.HTTP_400_BAD_REQUEST

    def test_confirm_reset_rejects_expired_token(self, api_client, active_user, settings):
        settings.PASSWORD_RESET_TIMEOUT = 1800
        base_now = datetime(2026, 12, 4, 10, 0, 0)

        with mock.patch('django.contrib.auth.tokens.PasswordResetTokenGenerator._now', return_value=base_now):
            uid, token = PasswordResetService.generate_reset_credentials(active_user)

        expired_now = base_now + timedelta(minutes=31)
        with mock.patch('django.contrib.auth.tokens.PasswordResetTokenGenerator._now', return_value=expired_now):
            res = api_client.post(
                reverse('users_api_v1:auth-password-reset-confirm'),
                {
                    'uid': uid,
                    'token': token,
                    'new_password': 'BrandNewPassword123!',
                    'confirm_password': 'BrandNewPassword123!',
                },
                format='json',
            )
            assert res.status_code == status.HTTP_400_BAD_REQUEST
            assert res.json()['code'] == 'invalid_or_expired_token'

    def test_reset_token_invalidated_when_auth_state_changes(self, api_client, active_user):
        uid, token = PasswordResetService.generate_reset_credentials(active_user)

        # Logging in updates last_login, invalidating prior reset token
        login_res = api_client.post(
            reverse('users_api_v1:auth-login'),
            {'email': active_user.email, 'password': 'InitialPassword123!'},
            format='json',
        )
        assert login_res.status_code == status.HTTP_200_OK

        res = api_client.post(
            reverse('users_api_v1:auth-password-reset-confirm'),
            {
                'uid': uid,
                'token': token,
                'new_password': 'BrandNewPassword123!',
                'confirm_password': 'BrandNewPassword123!',
            },
            format='json',
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_confirm_reset_rejects_mismatch_and_weak_password(self, api_client, active_user):
        uid, token = PasswordResetService.generate_reset_credentials(active_user)
        confirm_url = reverse('users_api_v1:auth-password-reset-confirm')

        mismatch_res = api_client.post(
            confirm_url,
            {
                'uid': uid,
                'token': token,
                'new_password': 'BrandNewPassword123!',
                'confirm_password': 'MismatchPassword123!',
            },
            format='json',
        )
        assert mismatch_res.status_code == status.HTTP_400_BAD_REQUEST
        assert 'confirm_password' in mismatch_res.data

        weak_res = api_client.post(
            confirm_url,
            {
                'uid': uid,
                'token': token,
                'new_password': 'weakpassword',
                'confirm_password': 'weakpassword',
            },
            format='json',
        )
        assert weak_res.status_code == status.HTTP_400_BAD_REQUEST
        assert 'new_password' in weak_res.data

    def test_all_existing_sessions_invalidated_after_password_reset(self, active_user):
        # Simulate two independent authenticated browser sessions
        session_client_1 = APIClient()
        session_client_2 = APIClient()
        login_url = reverse('users_api_v1:auth-login')
        me_url = reverse('users_api_v1:auth-me')

        assert session_client_1.post(
            login_url, {'email': active_user.email, 'password': 'InitialPassword123!'}, format='json'
        ).status_code == status.HTTP_200_OK
        assert session_client_2.post(
            login_url, {'email': active_user.email, 'password': 'InitialPassword123!'}, format='json'
        ).status_code == status.HTTP_200_OK

        assert session_client_1.get(me_url).status_code == status.HTTP_200_OK
        assert session_client_2.get(me_url).status_code == status.HTTP_200_OK

        active_user.refresh_from_db()
        uid, token = PasswordResetService.generate_reset_credentials(active_user)
        reset_res = session_client_1.post(
            reverse('users_api_v1:auth-password-reset-confirm'),
            {
                'uid': uid,
                'token': token,
                'new_password': 'RotatedPassword123!',
                'confirm_password': 'RotatedPassword123!',
            },
            format='json',
        )
        assert reset_res.status_code == status.HTTP_200_OK

        # Both the client that reset and the other pre-existing session must now be 401
        assert session_client_1.get(me_url).status_code == status.HTTP_401_UNAUTHORIZED
        assert session_client_2.get(me_url).status_code == status.HTTP_401_UNAUTHORIZED

    def test_password_reset_rate_limiting_and_non_enumeration(self, api_client, active_user):
        url = reverse('users_api_v1:auth-password-reset')

        for target_email in (active_user.email, 'unregistered_target@example.com'):
            for _ in range(3):
                res = api_client.post(url, {'email': target_email}, format='json')
                assert res.status_code == status.HTTP_200_OK

            limited = api_client.post(url, {'email': target_email}, format='json')
            assert limited.status_code == status.HTTP_429_TOO_MANY_REQUESTS
            assert limited.json()['code'] == 'rate_limited'

    def test_password_reset_rate_limit_is_atomic_under_concurrency(self, active_user):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(
                pool.map(lambda _: PasswordResetService.check_request_rate_limit(active_user.email), range(8))
            )

        assert results.count(True) == 3
        assert results.count(False) == 5
