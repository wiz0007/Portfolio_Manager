"""Management command to synchronize mutual fund portfolio holdings and composition."""
import sys

from django.core.management.base import BaseCommand

from apps.market_data.services.mutual_fund_service import MutualFundMarketDataService


class Command(BaseCommand):
    help = 'Fetches portfolio composition, sector mix, and underlying holdings for active mutual funds.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--schemes',
            type=str,
            help='Comma-separated list of scheme codes or symbols to sync (default: all active schemes).',
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit the number of mutual fund instruments processed.',
        )

    def handle(self, *args, **options):
        schemes_arg = options.get('schemes')
        limit = options.get('limit')
        scheme_codes = [s.strip() for s in schemes_arg.split(',') if s.strip()] if schemes_arg else None
        self.stdout.write(self.style.NOTICE('Synchronizing mutual fund portfolio composition...'))
        try:
            res = MutualFundMarketDataService.sync_composition(scheme_codes=scheme_codes, limit=limit)
            for err in res.get('errors', []):
                self.stdout.write(self.style.WARNING(f"Warning: {err}"))
            self.stdout.write(self.style.SUCCESS(
                f"Mutual fund composition synced: synced={res['synced']}/{res['total']}, "
                f"created={res['created']}, updated={res['updated']}"
            ))
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"Mutual fund composition sync failed: {exc}"))
            sys.exit(1)
