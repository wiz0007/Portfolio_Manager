import logging

from django.core.management.base import BaseCommand
from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone

from apps.admin_panel.models import AdminLoginRateLimit
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Safely purge expired, unblocked admin login rate-limit records in bounded batches.'

    def add_arguments(self, parser):
        parser.add_argument('--retention-days', type=int, default=AdminLoginRateLimitService.RETENTION_DAYS)
        parser.add_argument('--batch-size', type=int, default=500)
        parser.add_argument('--max-batches', type=int, default=20)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        retention_days = max(int(options['retention_days']), 1)
        batch_size = max(int(options['batch_size']), 1)
        max_batches = max(int(options['max_batches']), 1)
        dry_run = bool(options['dry_run'])

        now = timezone.now()
        cutoff = now - timezone.timedelta(days=retention_days)
        base_qs = (
            AdminLoginRateLimit.objects.using('default')
            .filter(window_started_at__lt=cutoff)
            .filter(Q(blocked_until__isnull=True) | Q(blocked_until__lte=cutoff))
            .order_by('id')
        )

        if dry_run:
            eligible = base_qs.count()
            self.stdout.write(self.style.SUCCESS(f'Dry run: {eligible} expired rate-limit records eligible.'))
            return

        total_deleted = 0
        try:
            for _ in range(max_batches):
                batch_ids = list(base_qs.values_list('id', flat=True)[:batch_size])
                if not batch_ids:
                    break
                deleted, _ = (
                    AdminLoginRateLimit.objects.using('default')
                    .filter(id__in=batch_ids)
                    .delete()
                )
                total_deleted += deleted
                if len(batch_ids) < batch_size:
                    break
        except DatabaseError:
            logger.exception('Failed during cleanup_admin_rate_limits on default database.')
            raise

        logger.info('Cleaned up %d expired admin rate-limit records.', total_deleted)
        self.stdout.write(self.style.SUCCESS(f'Deleted {total_deleted} expired admin rate-limit records.'))
