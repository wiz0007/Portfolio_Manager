"""Management command to synchronize equity market caps and cap-tier classifications."""
import sys

from django.core.management.base import BaseCommand

from apps.market_data.services.equity_service import EquityMarketDataService


class Command(BaseCommand):
    help = 'Fetches market capitalization from Yahoo Finance for active equities and stores SEBI cap tiers.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--symbols',
            type=str,
            help='Comma-separated list of equity symbols to sync (default: all active equities).',
        )

    def handle(self, *args, **options):
        symbols_arg = options.get('symbols')
        symbols = [s.strip().upper() for s in symbols_arg.split(',') if s.strip()] if symbols_arg else None
        self.stdout.write(self.style.NOTICE('Synchronizing equity market capitalizations...'))
        try:
            res = EquityMarketDataService.sync_fundamentals(symbols=symbols)
            self.stdout.write(self.style.SUCCESS(
                f"Equity fundamentals synced: resolved={res['resolved']}/{res['total']}, "
                f"created={res['created']}, updated={res['updated']}"
            ))
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"Equity fundamentals sync failed: {exc}"))
            sys.exit(1)
