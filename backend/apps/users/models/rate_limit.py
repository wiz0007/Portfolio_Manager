import uuid

from django.db import models
from django.utils import timezone


class SharedRateLimit(models.Model):
    """
    Atomic database-backed fixed-window rate-limit counter on the operational ('default')
    database, providing cross-worker shared enforcement when Redis is not configured.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bucket_key = models.CharField(max_length=255, unique=True, db_index=True)
    attempt_count = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'shared_rate_limits'
        verbose_name = 'shared rate limit'
        verbose_name_plural = 'shared rate limits'
