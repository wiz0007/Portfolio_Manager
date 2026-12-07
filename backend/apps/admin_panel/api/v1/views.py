"""Administrative API views (Sprint 1 foundation)."""
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admin_panel.api.v1.serializers import AdminMeSerializer
from apps.admin_panel.permissions import IsAdminStaffUser
from core.authentication import EnforcedSessionAuthentication


class AdminBaseAPIView(APIView):
    authentication_classes = [EnforcedSessionAuthentication]
    permission_classes = [IsAdminStaffUser]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        response['Pragma'] = 'no-cache'
        return response


class AdminMeView(AdminBaseAPIView):
    """Verify and return the authenticated administrator's minimal session identity."""

    @extend_schema(
        responses={200: AdminMeSerializer},
        summary='Verify authenticated administrator session',
        tags=['Admin'],
    )
    def get(self, request):
        serializer = AdminMeSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)
