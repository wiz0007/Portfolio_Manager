from unittest import mock

import pytest
from django.db import OperationalError
from rest_framework import status
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db(databases='__all__')
def test_health_check_healthy(api_client):
    """Test health check returns 200 OK and connected status when database is reachable."""
    response = api_client.get('/api/v1/health/')
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "status": "healthy",
        "database": "connected"
    }


def test_health_check_unhealthy(api_client):
    """Test health check returns 503 Service Unavailable when database fails, with no leaked details."""
    with mock.patch("django.db.connection.ensure_connection", side_effect=OperationalError("password authentication failed for user secret_user")):
        response = api_client.get('/api/v1/health/')
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        data = response.json()
        assert data == {
            "status": "unhealthy",
            "database": "unavailable"
        }
        # Guarantee no leaked credentials or stack traces
        assert "password" not in str(data)
        assert "secret_user" not in str(data)


@pytest.mark.django_db
def test_health_observability_requires_dual_allowlisted_admin(api_client):
    """Staff accounts outside ADMIN_ALLOWED_EMAILS/AdminEmailAllowlist are denied observability access."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    plain_staff = User.objects.create_user(
        email="staff_unlisted@example.com",
        password="StrongPassword123!",
        full_name="Plain Staff",
        is_staff=True,
    )
    api_client.force_authenticate(user=plain_staff)
    res = api_client.get('/api/v1/health/observability/')
    assert res.status_code == status.HTTP_403_FORBIDDEN
