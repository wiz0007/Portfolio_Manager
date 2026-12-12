import logging
from datetime import datetime

from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone

from apps.users.models import User

logger = logging.getLogger(__name__)

SESSION_CLEANUP_CURSOR_KEY = 'admin_panel:cleanup_inactive_sessions:cursor'
SESSION_CLEANUP_CURSOR_TTL = 86400


class Command(BaseCommand):
    help = 'Safely purge expired sessions and forward-progressing batches of deactivated-user sessions.'

    def add_arguments(self, parser):
        parser.add_argument('--batch-size', type=int, default=500)
        parser.add_argument('--max-batches', type=int, default=20)
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--reset-cursor', action='store_true')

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
            scanned_batches = 0
            if options.get('reset_cursor'):
                cache.delete(SESSION_CLEANUP_CURSOR_KEY)

            cursor = cache.get(SESSION_CLEANUP_CURSOR_KEY)
            last_expire = None
            last_key = None
            if isinstance(cursor, dict) and cursor.get('expire_date') and cursor.get('session_key'):
                try:
                    last_expire = datetime.fromisoformat(cursor['expire_date'])
                    last_key = str(cursor['session_key'])
                except (TypeError, ValueError):
                    last_expire = None
                    last_key = None

            if inactive_user_ids:
                reached_end = False
                for _ in range(max_batches):
                    batch_qs = Session.objects.using('default').filter(expire_date__gte=now)
                    if last_expire is not None and last_key is not None:
                        batch_qs = batch_qs.filter(
                            Q(expire_date__gt=last_expire)
                            | Q(expire_date=last_expire, session_key__gt=last_key)
                        )
                    batch = list(
                        batch_qs.order_by('expire_date', 'session_key')
                        .only('session_key', 'session_data', 'expire_date')[:batch_size]
                    )
                    if not batch:
                        reached_end = True
                        break

                    scanned_batches += 1
                    last_row = batch[-1]
                    last_expire = last_row.expire_date
                    last_key = last_row.session_key

                    keys_to_delete = []
                    for sess in batch:
                        try:
                            decoded = sess.get_decoded()
                            if str(decoded.get('_auth_user_id', '')) in inactive_user_ids:
                                keys_to_delete.append(sess.session_key)
                        except Exception:
                            continue

                    if keys_to_delete:
                        cnt, _ = Session.objects.using('default').filter(
                            session_key__in=keys_to_delete
                        ).delete()
                        deleted_inactive += cnt

                    if len(batch) < batch_size:
                        reached_end = True
                        break

                if reached_end:
                    cache.delete(SESSION_CLEANUP_CURSOR_KEY)
                elif last_expire is not None and last_key is not None:
                    cache.set(
                        SESSION_CLEANUP_CURSOR_KEY,
                        {'expire_date': last_expire.isoformat(), 'session_key': last_key},
                        timeout=SESSION_CLEANUP_CURSOR_TTL,
                    )
            else:
                cache.delete(SESSION_CLEANUP_CURSOR_KEY)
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
