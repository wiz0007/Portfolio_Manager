import pytest
from rest_framework import status

from apps.ai_insights.providers.openai_client import OpenAIResponsesClient


@pytest.mark.django_db
class TestAISuspension:
    """
    Verification tests for Sprint 10 AI Integration Suspension.
    Ensures the platform gracefully operates with AI disabled without regressions or leaked errors.
    """

    def test_ai_status_when_suspended(self, auth_client, settings):
        settings.AI_INSIGHTS_ENABLED = False

        response = auth_client.get('/api/v1/ai/status/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['enabled'] is False
        assert data['status'] == 'disabled'
        assert data['code'] == 'AI_FEATURE_DISABLED'
        assert 'suspended' in data['message'].lower()

    def test_ai_status_when_enabled(self, auth_client, settings):
        settings.AI_INSIGHTS_ENABLED = True

        response = auth_client.get('/api/v1/ai/status/')
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data['enabled'] is True
        assert data['status'] == 'enabled'
        assert data['code'] == 'AI_FEATURE_ENABLED'

    def test_ai_explain_rejected_immediately_when_suspended(self, auth_client, settings):
        settings.AI_INSIGHTS_ENABLED = False

        # Even with invalid UUID or empty payload, the suspension gate must reject early
        payload = {
            'portfolio_id': '00000000-0000-0000-0000-000000000000',
            'question': 'How is my portfolio doing?',
        }
        response = auth_client.post('/api/v1/ai/explain/', payload, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert 'error' in data
        assert data['error']['code'] == 'AI_FEATURE_DISABLED'
        assert 'suspended' in data['error']['message'].lower()

    def test_system_startup_without_openai_api_key(self, settings):
        settings.AI_INSIGHTS_ENABLED = False
        settings.OPENAI_API_KEY = ''

        client = OpenAIResponsesClient()
        assert client.is_configured is False
