import uuid

from django.conf import settings
from django.db import models


class Notification(models.Model):
    """
    Durable in-app notification record for watchlist price alerts, system events,
    and portfolio milestones.
    """

    class NotificationType(models.TextChoices):
        PRICE_ALERT = 'PRICE_ALERT', 'Price Alert'
        SYSTEM = 'SYSTEM', 'System'
        TRANSACTION = 'TRANSACTION', 'Transaction'
        MARKET_UPDATE = 'MARKET_UPDATE', 'Market Update'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        db_index=True,
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=32,
        choices=NotificationType.choices,
        default=NotificationType.PRICE_ALERT,
        db_index=True,
    )
    is_read = models.BooleanField(default=False, db_index=True)
    data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='notif_user_created_idx'),
            models.Index(fields=['user', 'is_read'], name='notif_user_read_idx'),
        ]

    def __str__(self) -> str:
        return f"Notification({self.user.email}: {self.title})"
