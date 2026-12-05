"""Management command to safely and idempotently seed 20 demo user portfolios."""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.portfolios.services.demo_seed import (
    DemoPortfolioSeedError,
    DemoPortfolioSeedService,
)


class Command(BaseCommand):
    help = (
        'Idempotently seed 20 realistic demo users, portfolios, holdings across all 7 categories, '
        'transactions, and valuation histories.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview environment, target date, and planned counts without mutating the database.',
        )
        parser.add_argument(
            '--enable',
            action='store_true',
            help='Explicitly confirm seeding when DEMO_SEED_ENABLED is not already True in settings.',
        )
        parser.add_argument(
            '--allow-production',
            action='store_true',
            help='Explicit confirmation required in addition to DEMO_SEED_ENABLED=True for production environments.',
        )
        parser.add_argument(
            '--target-date',
            type=str,
            default=None,
            help='Effective end date in YYYY-MM-DD (clamped to current effective market date).',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        enable = options['enable']
        allow_prod = options['allow_production']
        raw_target = options['target_date']

        parsed_target = None
        if raw_target:
            try:
                parsed_target = date.fromisoformat(raw_target)
            except ValueError as exc:
                raise CommandError(f"Invalid --target-date '{raw_target}': use YYYY-MM-DD.") from exc

        plan = DemoPortfolioSeedService.preview_plan(target_date=parsed_target)
        self.stdout.write(
            f"[DemoSeed] environment={plan['environment']} | "
            f"target_date={plan['effective_target_date']} | "
            f"planned_users={plan['planned_users']} | "
            f"planned_portfolios={plan['planned_portfolios']} | "
            f"planned_holdings={plan['planned_holdings']} | "
            f"categories={','.join(plan['covered_categories'])}"
        )

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN: No database changes were made.'))
            return

        try:
            result = DemoPortfolioSeedService.seed(
                target_date=parsed_target,
                force_enable=enable,
                allow_production=allow_prod,
            )
        except DemoPortfolioSeedError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS(
            f"Demo seeding complete: users_created={result['users_created']}, "
            f"users_existing={result['users_existing']}, "
            f"portfolios_created={result['portfolios_created']}, "
            f"investments_created={result['investments_created']}, "
            f"transactions_created={result['transactions_created']}, "
            f"valuations_created={result['valuations_created']}"
        ))
