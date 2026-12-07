"""
Safe, idempotent management command to bootstrap or manage Source B
(AdminEmailAllowlist DB entries) via AdminAllowlistService without granting is_staff/is_superuser.
"""
from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.utils import timezone

from apps.admin_panel.models import AdminEmailAllowlist
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.authorization_service import AdminAuthorizationService


class Command(BaseCommand):
    help = (
        'Idempotently register or update an administrator email in the operational DB allowlist '
        '(Source B). Preserves existing enabled/expiry/reason flags unless explicitly specified. '
        'Does NOT grant is_staff/is_superuser and does NOT modify ADMIN_ALLOWED_EMAILS env.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True, help='Administrator email address to allowlist.')
        parser.add_argument('--reason', default=None, help='Optional audit reason to set.')

        state_group = parser.add_mutually_exclusive_group()
        state_group.add_argument('--enable', action='store_true', help='Explicitly enable the allowlist entry.')
        state_group.add_argument('--disable', action='store_true', help='Explicitly disable the allowlist entry.')

        expiry_group = parser.add_mutually_exclusive_group()
        expiry_group.add_argument('--expires-days', type=int, default=None, help='Set expiry in days from now.')
        expiry_group.add_argument('--clear-expiry', action='store_true', help='Clear any existing expiry timestamp.')

    def handle(self, *args, **options):
        raw_email = (options['email'] or '').strip()
        if not raw_email or '*' in raw_email or ' ' in raw_email:
            raise CommandError('Provide a valid, exact email address (wildcards are not permitted).')

        normalized = AdminEmailAllowlist.normalize_email_value(raw_email)
        try:
            validate_email(normalized)
        except DjangoValidationError as exc:
            raise CommandError(f"Invalid email address '{raw_email}'.") from exc

        expires_days = options.get('expires_days')
        if expires_days is not None and expires_days <= 0:
            raise CommandError('--expires-days must be a positive integer.')

        expires_at = timezone.now() + timedelta(days=expires_days) if expires_days else None
        clear_expiry = bool(options.get('clear_expiry', False))

        enable = None
        if options.get('enable'):
            enable = True
        elif options.get('disable'):
            enable = False

        reason = options.get('reason')
        if reason is not None:
            reason = str(reason).strip()

        entry, status_label = AdminAllowlistService.bootstrap_entry(
            email=normalized,
            enable=enable,
            expires_at=expires_at,
            clear_expiry=clear_expiry,
            reason=reason,
        )

        env_present = AdminAuthorizationService.is_env_allowed(normalized)
        self.stdout.write(
            self.style.SUCCESS(
                f"Admin DB allowlist {status_label}: email={normalized} enabled={entry.is_enabled} "
                f"env_allowlist_match={env_present}"
            )
        )
        if not env_present:
            self.stdout.write(
                self.style.WARNING(
                    'Note: Dual-source authorization requires this email in ADMIN_ALLOWED_EMAILS as well, '
                    'plus an active User with is_staff=True.'
                )
            )
