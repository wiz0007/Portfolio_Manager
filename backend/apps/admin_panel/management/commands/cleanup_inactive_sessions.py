import logging

from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand
from django.db import DatabaseError
from django.utils import timezone

from apps.users.models import User

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Safely purge expired sessions and bounded batches of deactivated-user sessions.'

    def add_arguments(self, parser):
        parser.add_argument('--batch-size', type=int, default=500)
        parser.add_argument('--max-batches', type=int, default=20)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        batch_size = max(int(options['batch_size']), 1)
        max_batches = max(int(options['max_batches']), 1)
        dry_run = bool(options['dry_run'])
        now = timezone.now()

        try:
            expired_qs = Session.objects.using('default').filter(expire_date__lt=now)
            if dry_run:
                exp_count = expired_qs.count()
                self.stdout.write(self.style.SUCCESS(f'Dry run: {exp_count} expired session rows eligible.'))
                return

            deleted_expired = 0
            for _ in range(max_batches):
                keys = list(expired_qs.order_by('expire_date').values_list('session_key', flat=True)[:batch_size])
                if not keys:
                    break
                count, _ = Session.objects.using('default').filter(session_key__in=keys).delete()
                deleted_expired += count
                if len(keys) < batch_size:
                    break

            inactive_user_ids = set(
                str(uid)
                for uid in User.objects.using('default')
                .filter(is_active=False)
                .values_list('id', flat=True)
            )
            deleted_inactive = 0
            if inactive_user_ids:
                active_sessions = (
                    Session.objects.using('default')
                    .filter(expire_date__gte=now)
                    .order_by('expire_date')
                    .only('session_key', 'session_data')[: batch_size * max_batches]
                )
                keys_to_delete = []
                for sess in active_sessions.iterator(chunk_size=200):
                    try:
                        decoded = sess.get_decoded()
                        if str(decoded.get('_auth_user_id', '')) in inactive_user_ids:
                            keys_to_delete.append(sess.session_key)
                            if len(keys_to_delete) >= batch_size:
                                cnt, _ = Session.objects.using('default').filter(
                                    session_key__in=keys_to_delete
                                ).delete()
                                deleted_inactive += cnt
                                keys_to_delete.clear()
                    except Exception:
                        continue
                if keys_to_delete:
                    cnt, _ = Session.objects.using('default').filter(
                        session_key__in=keys_to_delete
                    ).delete()
                    deleted_inactive += cnt
        except DatabaseError:
            logger.exception('Failed during cleanup_inactive_sessions on default database.')
            raise

        logger.info(
            'Cleaned up %d expired sessions and %d inactive-user sessions.',
            deleted_expired,
            deleted_inactive,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'Deleted {deleted_expired} expired sessions and {deleted_inactive} inactive-user sessions.'
            )
        )
