from datetime import date

from django.core.management.base import BaseCommand

from apps.market_data.services.fx_ingestion_service import FXIngestionService


class Command(BaseCommand):
    help = "Ingest daily foreign exchange (FX) rates for multi-currency portfolio valuation."

    def add_arguments(self, parser):
        parser.add_argument(
            '--base',
            type=str,
            default='USD',
            help='Base currency (default: USD)',
        )
        parser.add_argument(
            '--quotes',
            type=str,
            nargs='+',
            default=['INR', 'EUR', 'GBP'],
            help='Quote currencies (default: INR EUR GBP)',
        )
        parser.add_argument(
            '--date',
            type=str,
            default=None,
            help='Target date YYYY-MM-DD (default: today)',
        )

    def handle(self, *args, **options):
        base = options['base']
        quotes = options['quotes']
        date_str = options.get('date')
        target_date = date.fromisoformat(date_str) if date_str else None

        self.stdout.write(f"Ingesting FX rates for {base} -> {quotes} on {target_date or 'latest'}...")
        result = FXIngestionService.ingest_rates(
            base_currency=base,
            quote_currencies=quotes,
            as_of_date=target_date,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully ingested {result['rates_ingested']} rates (Created: {result['created']}, "
                f"Updated: {result['updated']}) via {result['source']}."
            )
        )
