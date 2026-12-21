from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.api.v1.serializers import NotificationSerializer
from apps.notifications.models import Notification
from core.pagination import StandardResultsPagination
from core.permissions import IsAuthenticatedAndEmailVerified


class NotificationListView(generics.ListAPIView):
    """List authenticated user's notifications ordered by newest first."""

    permission_classes = [IsAuthenticatedAndEmailVerified]
    serializer_class = NotificationSerializer
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

    @extend_schema(
        summary="List User Notifications",
        description="Returns user's in-app notifications with pagination.",
        responses={200: NotificationSerializer(many=True)},
        tags=["Notifications"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NotificationUnreadCountView(APIView):
    """Retrieve total count of unread notifications for the user."""

    permission_classes = [IsAuthenticatedAndEmailVerified]

    @extend_schema(
        summary="Get Unread Notification Count",
        description="Returns integer count of unread in-app notifications.",
        responses={200: dict},
        tags=["Notifications"],
    )
    def get(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({"unread_count": count}, status=status.HTTP_200_OK)


class NotificationMarkReadView(APIView):
    """Mark a specific notification as read."""

    permission_classes = [IsAuthenticatedAndEmailVerified]

    @extend_schema(
        summary="Mark Notification as Read",
        description="Updates is_read to true for a user-owned notification.",
        responses={200: NotificationSerializer},
        tags=["Notifications"],
    )
    def post(self, request, pk):
        try:
            notif = Notification.objects.get(pk=pk, user=request.user)
        except Notification.DoesNotExist:
            return Response({"detail": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)

        notif.is_read = True
        notif.save(update_fields=['is_read'])
        return Response(NotificationSerializer(notif).data, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    """Mark all user notifications as read."""

    permission_classes = [IsAuthenticatedAndEmailVerified]

    @extend_schema(
        summary="Mark All Notifications as Read",
        description="Batch updates all unread notifications to read for the current user.",
        responses={200: dict},
        tags=["Notifications"],
    )
    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"marked_read_count": updated}, status=status.HTTP_200_OK)
