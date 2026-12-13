"""
Idempotent backend service for seeding 20 realistic demo user profiles,
multi-portfolio holdings across all 7 asset categories, transaction ledgers,
and historical + current valuation records.
"""
import hashlib
import math
import os
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone as dj_timezone

from apps.analytics.models.fx import FXRate
from apps.assets.models.details import (
    BondDetail,
    CashAccountDetail,
    CryptoDetail,
    DepositDetail,
    EquityDetail,
    GoldDetail,
    MutualFundDetail,
    RealEstateDetail,
)
from apps.assets.models.investment import Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.market_data.models.coverage import (
    CollectionCadence,
    InstrumentCoverage,
    PriceType,
    QuotationUnit,
)
from apps.market_data.models.instrument import AssetClass, Instrument, InstrumentStatus
from apps.market_data.models.instrument_reference import MarketInstrumentReference
from apps.market_data.models.provider_mapping import ProviderInstrumentMapping
from apps.market_data.models.series import MarketDataSeries
from apps.market_data.services.price_resolver import PriceResolver, ResolutionStatus
from apps.portfolios.models import Portfolio
from apps.portfolios.services.demo_seed.catalog import (
    DEMO_FX_ANCHORS,
    DEMO_INSTRUMENT_DEFINITIONS,
    DEMO_USER_PROFILES,
)
from apps.users.models import User

MARKET_TZ = ZoneInfo('Asia/Kolkata')
TWO_PLACES = Decimal('0.01')
FOUR_PLACES = Decimal('0.0001')


class DemoPortfolioSeedError(RuntimeError):
    """Raised when demo portfolio seeding violates environment or safety guards."""


def _q2(val: Decimal) -> Decimal:
    return Decimal(str(val)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _q4(val: Decimal) -> Decimal:
    return Decimal(str(val)).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)


def _month_end_or_target(start: date, end: date) -> List[date]:
    """Build sorted chronological sample dates (start + monthly steps + end)."""
    if start >= end:
        return [end]
    dates = [start]
    cur_year, cur_month = start.year, start.month
    while True:
        if cur_month == 12:
            cur_year += 1
            cur_month = 1
        else:
            cur_month += 1
        day = min(start.day, 28)
        candidate = date(cur_year, cur_month, day)
        if candidate >= end:
            break
        dates.append(candidate)
    if dates[-1] != end:
        dates.append(end)
    return dates


def _deterministic_wave(key: str, step_idx: int, total_steps: int, amplitude: float = 0.035) -> float:
    """Smooth deterministic market oscillation factor centered near linear progression."""
    if total_steps <= 1:
        return 0.0
    seed = int(hashlib.md5(f"{key}:{step_idx}".encode('utf-8')).hexdigest()[:6], 16)
    jitter = ((seed % 1000) / 1000.0 - 0.5) * amplitude
    wave = math.sin((step_idx / max(total_steps - 1, 1)) * math.pi * 2.5) * (amplitude * 0.65)
    return jitter + wave


class DemoPortfolioSeedService:
    """Controlled, idempotent seeder for 20 varied demo portfolios."""

    @classmethod
    def get_environment_name(cls) -> str:
        settings_mod = os.getenv('DJANGO_SETTINGS_MODULE', '')
        env_var = os.getenv('ENVIRONMENT', '').strip()
        if getattr(settings, 'TESTING', False) or 'settings.test' in settings_mod:
            return 'test'
        if 'production' in settings_mod.lower() or env_var.lower() == 'production':
            return 'production'
        if not settings.DEBUG and not getattr(settings, 'TESTING', False):
            # Treat DEBUG=False outside test settings cautiously unless development
            if 'development' in settings_mod.lower() or env_var.lower() in ('dev', 'development', 'local'):
                return 'development'
            return 'production-like'
        return env_var.lower() or 'development'

    @classmethod
    def is_production_like(cls) -> bool:
        env = cls.get_environment_name()
        return env in ('production', 'production-like')

    @classmethod
    def check_safety_guards(cls, force_enable: bool = False, allow_production: bool = False) -> None:
        enabled = getattr(settings, 'DEMO_SEED_ENABLED', False) or force_enable
        if not enabled:
            raise DemoPortfolioSeedError(
                'Demo portfolio seeding is disabled. Set DEMO_SEED_ENABLED=True or pass --enable explicitly.'
            )
        if cls.is_production_like():
            if not (allow_production and getattr(settings, 'DEMO_SEED_ENABLED', False)):
                raise DemoPortfolioSeedError(
                    'Refusing to seed demo portfolios in production environment without explicit '
                    'DEMO_SEED_ENABLED=True and --allow-production confirmation.'
                )

    @classmethod
    def resolve_effective_target_date(cls, target_date: Optional[date] = None) -> date:
        today = dj_timezone.now().astimezone(MARKET_TZ).date()
        if target_date is None:
            return today
        return min(target_date, today)

    @classmethod
    def preview_plan(cls, target_date: Optional[date] = None) -> Dict[str, Any]:
        eff_date = cls.resolve_effective_target_date(target_date)
        portfolio_count = sum(len(u['portfolios']) for u in DEMO_USER_PROFILES)
        holding_count = sum(
            len(p['holdings'])
            for u in DEMO_USER_PROFILES
            for p in u['portfolios']
        )
        categories = sorted({
            h['category']
            for u in DEMO_USER_PROFILES
            for p in u['portfolios']
            for h in p['holdings']
        })
        return {
            'environment': cls.get_environment_name(),
            'is_production_like': cls.is_production_like(),
            'demo_seed_enabled': bool(getattr(settings, 'DEMO_SEED_ENABLED', False)),
            'effective_target_date': eff_date.isoformat(),
            'planned_users': len(DEMO_USER_PROFILES),
            'planned_portfolios': portfolio_count,
            'planned_holdings': holding_count,
            'planned_instruments': len(DEMO_INSTRUMENT_DEFINITIONS),
            'covered_categories': categories,
        }

    @classmethod
    def seed(
        cls,
        target_date: Optional[date] = None,
        force_enable: bool = False,
        allow_production: bool = False,
    ) -> Dict[str, Any]:
        """Run complete idempotent demo dataset seed and return exact counts."""
        cls.check_safety_guards(force_enable=force_enable, allow_production=allow_production)
        eff_date = cls.resolve_effective_target_date(target_date)

        instruments_map, inst_stats = cls._ensure_canonical_instruments(eff_date)
        fx_stats = cls._ensure_fx_rates(eff_date)

        users_created = 0
        users_existing = 0
        portfolios_created = 0
        investments_created = 0
        transactions_created = 0
        valuations_created = 0

        for profile in DEMO_USER_PROFILES:
            with transaction.atomic(using='default'):
                user, u_created = cls._ensure_demo_user(profile)
                if u_created:
                    users_created += 1
                else:
                    users_existing += 1

                for p_def in profile['portfolios']:
                    portfolio, p_created = Portfolio.objects.using('default').get_or_create(
                        user=user,
                        name=p_def['name'],
                        defaults={
                            'description': p_def['description'],
                            'base_currency': p_def['base_currency'],
                        },
                    )
                    if p_created:
                        portfolios_created += 1

                    for h_def in p_def['holdings']:
                        h_stats = cls._ensure_holding(
                            user=user,
                            portfolio=portfolio,
                            h_def=h_def,
                            instruments_map=instruments_map,
                            effective_target=eff_date,
                        )
                        investments_created += h_stats['investments_created']
                        transactions_created += h_stats['transactions_created']
                        valuations_created += h_stats['valuations_created']

        return {
            'environment': cls.get_environment_name(),
            'effective_target_date': eff_date.isoformat(),
            'users_created': users_created,
            'users_existing': users_existing,
            'total_demo_users': len(DEMO_USER_PROFILES),
            'portfolios_created': portfolios_created,
            'investments_created': investments_created,
            'transactions_created': transactions_created,
            'valuations_created': valuations_created,
            'instruments': inst_stats,
            'fx_rates_created': fx_stats,
        }

    @classmethod
    def _ensure_canonical_instruments(cls, eff_date: date) -> Tuple[Dict[str, Instrument], Dict[str, int]]:
        instruments_map: Dict[str, Instrument] = {}
        created = 0
        reused = 0

        for item in DEMO_INSTRUMENT_DEFINITIONS:
            sym = item['symbol']
            ac = item['asset_class']
            scheme_code = item.get('scheme_code')
            inst = None
            if ac == AssetClass.MUTUAL_FUND and scheme_code:
                inst = Instrument.objects.using('default').filter(
                    scheme_code=scheme_code,
                    asset_class=ac,
                ).order_by('created_at').first()
            if inst is None:
                inst = Instrument.objects.using('default').filter(
                    symbol=sym,
                    asset_class=ac,
                ).first()
            if inst is None:
                inst = Instrument.objects.using('default').create(
                    symbol=sym,
                    name=item['name'],
                    asset_class=ac,
                    product_type=item.get('product_type', ac),
                    exchange=item.get('exchange', 'NSE'),
                    currency=item.get('currency', 'INR'),
                    isin=item.get('isin'),
                    scheme_code=item.get('scheme_code'),
                    status=InstrumentStatus.ACTIVE,
                    is_active=True,
                )
                created += 1
            else:
                reused += 1

            instruments_map[sym] = inst

            # Ensure MarketInstrumentReference projection in market_data DB
            MarketInstrumentReference.objects.using('market_data').update_or_create(
                id=inst.id,
                defaults={
                    'symbol': inst.symbol,
                    'name': inst.name,
                    'asset_class': inst.asset_class,
                    'product_type': inst.product_type or '',
                    'exchange': inst.exchange or '',
                    'currency': inst.currency or 'INR',
                    'isin': inst.isin,
                    'scheme_code': inst.scheme_code,
                    'is_active': inst.is_active,
                    'sync_version': max(inst.identity_version or 1, 1),
                },
            )

            # Ensure ProviderInstrumentMapping for MFAPI & COINGECKO instruments
            provider_name = item.get('provider_name')
            provider_symbol = item.get('provider_symbol')
            if provider_name and provider_symbol:
                ProviderInstrumentMapping.objects.using('market_data').get_or_create(
                    provider_name=provider_name,
                    provider_symbol=provider_symbol,
                    defaults={
                        'instrument_id': inst.id,
                        'is_primary': True,
                    },
                )

            # Ensure series & coverage config exists cleanly (does not create fake observations)
            if ac in (AssetClass.EQUITY, AssetClass.MUTUAL_FUND, AssetClass.CRYPTO):
                price_type = PriceType.NAV if ac == AssetClass.MUTUAL_FUND else PriceType.LTP
                unit = (
                    QuotationUnit.SHARES
                    if ac == AssetClass.EQUITY
                    else QuotationUnit.UNITS
                )
                source = (
                    'MFAPI'
                    if ac == AssetClass.MUTUAL_FUND
                    else ('COINGECKO' if ac == AssetClass.CRYPTO else 'YAHOO_FINANCE_FEED')
                )
                series = MarketDataSeries.objects.using('market_data').filter(
                    instrument_id=inst.id,
                    source=source,
                    price_type=price_type,
                    currency=inst.currency or 'INR',
                ).first()
                if series is None:
                    MarketDataSeries.objects.using('market_data').create(
                        instrument_id=inst.id,
                        exchange=inst.exchange or '',
                        source=source,
                        price_type=price_type,
                        currency=inst.currency or 'INR',
                        unit=unit,
                        pricing_methodology='OFFICIAL_NAV' if ac == AssetClass.MUTUAL_FUND else 'EOD',
                        adjustment_methodology='RAW',
                        description=f'Canonical series for {inst.symbol}',
                    )
                InstrumentCoverage.objects.using('market_data').update_or_create(
                    instrument_id=inst.id,
                    defaults={
                        'price_type': price_type,
                        'cadence': CollectionCadence.ON_DEMAND if ac == AssetClass.CRYPTO else CollectionCadence.EVERY_TRADING_DAY,
                        'freshness_hours': 24 if ac != AssetClass.CRYPTO else 2,
                        'grace_period_hours': 48,
                        'currency': inst.currency or 'INR',
                        'unit': unit,
                        'preferred_source': source,
                    },
                )

        return instruments_map, {'created': created, 'reused': reused}

    @classmethod
    def _ensure_fx_rates(cls, eff_date: date) -> int:
        created = 0
        for anchor in DEMO_FX_ANCHORS:
            _, was_created = FXRate.objects.using('default').get_or_create(
                base_currency=anchor['base'],
                quote_currency=anchor['quote'],
                effective_date=eff_date,
                defaults={
                    'rate': anchor['rate'],
                    'source': anchor['source'],
                    'is_published': True,
                },
            )
            if was_created:
                created += 1
        return created

    @classmethod
    def _ensure_demo_user(cls, profile: Dict[str, Any]) -> Tuple[User, bool]:
        from apps.portfolios.services.demo_seed.catalog import DEMO_LEGACY_EMAIL_DOMAIN

        email = profile['email'].lower().strip()
        password = profile.get('password') or f"@User{profile['index']:03d}"
        legacy_email = f"demo.user{profile['index']:02d}@{DEMO_LEGACY_EMAIL_DOMAIN}"

        existing = User.objects.using('default').filter(email__iexact=email).first()
        if existing is None:
            legacy_existing = User.objects.using('default').filter(
                email__iexact=legacy_email,
                is_demo=True,
            ).first()
            if legacy_existing is not None:
                existing = legacy_existing

        if existing is not None:
            if not existing.is_demo:
                raise DemoPortfolioSeedError(
                    f"Existing account {email} is marked is_demo=False; refusing to overwrite genuine user."
                )
            updates = []
            if existing.email.lower() != email:
                existing.email = email
                updates.append('email')
            if not existing.check_password(password):
                existing.set_password(password)
                updates.append('password')
            if existing.email_verified_at is None:
                existing.email_verified_at = dj_timezone.now()
                updates.append('email_verified_at')
            if updates:
                existing.save(using='default', update_fields=updates)
            return existing, False

        user = User.objects.create_user(
            email=email,
            password=None,
            full_name=profile['full_name'],
            is_demo=True,
            is_active=True,
            is_staff=False,
            is_superuser=False,
            email_verified_at=dj_timezone.now(),
            date_joined=profile.get('date_joined', dj_timezone.now()),
        )
        user.set_password(password)
        user.save(using='default', update_fields=['password'])
        return user, True

    @classmethod
    def _record_tx_idempotent(
        cls,
        investment: Investment,
        portfolio: Portfolio,
        user: User,
        tx_type: str,
        tx_date: date,
        units: Decimal,
        price_per_unit: Decimal,
        gross_amount: Decimal,
        fees: Decimal = Decimal('0'),
        taxes: Decimal = Decimal('0'),
        notes: str = '',
    ) -> int:
        exists = InvestmentTransaction.objects.using('default').filter(
            investment=investment,
            transaction_date=tx_date,
            transaction_type=tx_type,
            notes=notes,
        ).exists()
        if exists:
            return 0
        InvestmentTransaction.objects.using('default').create(
            investment=investment,
            portfolio=portfolio,
            user=user,
            transaction_type=tx_type,
            transaction_date=tx_date,
            units=_q4(units),
            price_per_unit=_q4(price_per_unit),
            amount=_q4(gross_amount),
            gross_amount=_q4(gross_amount),
            fees=_q4(fees),
            taxes=_q4(taxes),
            currency=investment.currency,
            notes=notes,
        )
        return 1

    @classmethod
    def _record_valuation_idempotent(
        cls,
        investment: Investment,
        user: User,
        val_date: date,
        amount: Decimal,
        valuation_method: str,
        source: str,
        provenance: str,
        notes: str = '',
    ) -> int:
        exists = InvestmentValuation.objects.using('default').filter(
            investment=investment,
            valuation_date=val_date,
            source=source,
        ).exists()
        if exists:
            return 0
        InvestmentValuation.objects.using('default').create(
            investment=investment,
            valuation_date=val_date,
            amount=_q4(max(amount, Decimal('0'))),
            currency=investment.currency,
            valuation_method=valuation_method,
            source=source,
            source_reference=str(investment.instrument.symbol if investment.instrument else investment.display_name)[:120],
            observed_at=datetime.combine(val_date, datetime.min.time(), tzinfo=MARKET_TZ).astimezone(timezone.utc),
            notes=notes,
            metadata={
                'is_demo': True,
                'provenance': provenance,
            },
            created_by=user,
        )
        return 1

    @classmethod
    def _resolve_live_price_if_available(cls, instrument: Optional[Instrument]) -> Optional[Tuple[Decimal, str]]:
        if instrument is None:
            return None
        price_type = PriceType.NAV if instrument.asset_class == AssetClass.MUTUAL_FUND else None
        resolved = PriceResolver.resolve_price(instrument, price_type=price_type)
        if (
            resolved.price is not None
            and resolved.status in (ResolutionStatus.AVAILABLE, ResolutionStatus.STALE)
            and not resolved.is_synthetic
        ):
            return resolved.price, resolved.source
        return None

    @classmethod
    def _ensure_holding(
        cls,
        user: User,
        portfolio: Portfolio,
        h_def: Dict[str, Any],
        instruments_map: Dict[str, Instrument],
        effective_target: date,
    ) -> Dict[str, int]:
        stats = {'investments_created': 0, 'transactions_created': 0, 'valuations_created': 0}

        inst_symbol = h_def.get('instrument_symbol')
        instrument = instruments_map.get(inst_symbol) if inst_symbol else None
        start_date = min(h_def['start_date'], effective_target)
        category = h_def['category']
        asset_type = h_def['asset_type']
        display_name = h_def['display_name']

        inv = Investment.objects.using('default').filter(
            user=user,
            portfolio=portfolio,
            display_name=display_name,
        ).first()
        if inv is None:
            inv = Investment.objects.using('default').create(
                user=user,
                portfolio=portfolio,
                instrument=instrument,
                category=category,
                asset_type=asset_type,
                display_name=display_name,
                currency=h_def.get('currency', 'INR'),
                valuation_method=h_def.get('valuation_method', 'MANUAL'),
                initial_value=Decimal('0'),
                current_value=Decimal('0'),
                notes=f"Demo holding ({category})",
            )
            stats['investments_created'] += 1

        milestones = _month_end_or_target(start_date, effective_target)
        inst_def = next(
            (d for d in DEMO_INSTRUMENT_DEFINITIONS if d['symbol'] == inst_symbol),
            None,
        )
        anchor_price = inst_def['base_price'] if inst_def else None

        initial_capital = Decimal('0')
        latest_value = Decimal('0')

        if category == 'cash':
            init_bal = h_def['initial_amount']
            rate_pct = h_def['interest_rate_pct']
            topup = h_def.get('topup_amount', Decimal('0'))
            det = h_def['details']

            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                Decimal('1'), init_bal, init_bal,
                notes='Opening demo bank balance',
            )
            cur_bal = init_bal
            topup_date = start_date + timedelta(days=min(90, max((effective_target - start_date).days // 2, 1)))
            if topup > 0 and topup_date < effective_target:
                stats['transactions_created'] += cls._record_tx_idempotent(
                    inv, portfolio, user, 'DEPOSIT', topup_date,
                    Decimal('1'), topup, topup,
                    notes='Demo salary / cash deposit',
                )
            initial_capital = init_bal + (topup if topup > 0 and topup_date < effective_target else Decimal('0'))

            # Generate bank balance progression snapshots
            for idx, m_date in enumerate(milestones):
                days_elapsed = max((m_date - start_date).days, 0)
                interest_accrued = init_bal * (rate_pct / Decimal('100')) * Decimal(str(days_elapsed / 365.0))
                topup_added = topup if (topup > 0 and m_date >= topup_date and topup_date < effective_target) else Decimal('0')
                val = _q2(init_bal + interest_accrued + topup_added)
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'BANK_BALANCE', 'DEMO_MANUAL_HISTORY', 'DEMO_MANUAL_HISTORY',
                    notes='Demo monthly bank balance snapshot',
                )
                cur_bal = val

            CashAccountDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'bank_name': det['bank_name'],
                    'account_nickname': det['account_nickname'],
                    'account_type': det['account_type'],
                    'masked_account_number': det['masked_account_number'],
                    'current_balance': _q4(cur_bal),
                    'balance_date': effective_target,
                    'interest_rate_pct': rate_pct,
                },
            )
            latest_value = cur_bal

        elif category == 'fixed_income' and asset_type in ('corporate_bond', 'sovereign_bond'):
            det = h_def['details']
            face = h_def['face_value']
            qty = h_def['quantity']
            coupon = h_def['coupon_rate_pct']
            maturity_date = h_def['maturity_date']
            principal = face * qty
            initial_capital = principal

            BondDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'bond_name': det['bond_name'],
                    'issuer_name': det['issuer_name'],
                    'bond_type': det['bond_type'],
                    'face_value': face,
                    'purchase_price': face,
                    'quantity': qty,
                    'coupon_rate_pct': coupon,
                    'coupon_frequency': det['coupon_frequency'],
                    'purchase_date': start_date,
                    'maturity_date': maturity_date,
                    'credit_rating': det['credit_rating'],
                },
            )
            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                qty, face, principal, notes='Initial bond subscription',
            )
            semi_date = start_date + timedelta(days=182)
            if semi_date <= effective_target:
                coupon_amt = _q2(principal * (coupon / Decimal('100')) / Decimal('2'))
                stats['transactions_created'] += cls._record_tx_idempotent(
                    inv, portfolio, user, 'INTEREST', semi_date,
                    Decimal('0'), Decimal('0'), coupon_amt, notes='Semi-annual coupon payout',
                )

            for m_date in milestones:
                days_since = max((m_date - start_date).days % 182, 0)
                accrued = principal * (coupon / Decimal('100')) * Decimal(str(days_since / 365.0))
                val = _q2(principal + accrued)
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'CONTRACTUAL', 'DEMO_CONTRACTUAL_HISTORY', 'DEMO_CONTRACTUAL_HISTORY',
                    notes='Bond face + accrued coupon valuation',
                )
                latest_value = val

        elif category == 'fixed_income':
            det = h_def['details']
            principal = h_def['principal']
            rate_pct = h_def['interest_rate_pct']
            tenure_m = h_def['tenure_months']
            maturity_date = start_date + timedelta(days=int(tenure_m * 30.4375))
            initial_capital = principal

            DepositDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'institution_name': det['institution_name'],
                    'deposit_nickname': det['deposit_nickname'],
                    'deposit_type': det['deposit_type'],
                    'deposit_number': det['deposit_number'],
                    'principal_amount': principal,
                    'start_date': start_date,
                    'tenure_value': Decimal(str(tenure_m)),
                    'tenure_unit': 'MONTHS',
                    'interest_rate_pct': rate_pct,
                    'compounding_frequency': det['compounding_frequency'],
                    'payout_type': det['payout_type'],
                    'maturity_date': maturity_date,
                    'is_senior_citizen': det.get('is_senior_citizen', False),
                },
            )
            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                Decimal('1'), principal, principal, notes=f"Opening deposit ({asset_type})",
            )
            n = Decimal('1') if det['compounding_frequency'] == 'ANNUALLY' else Decimal('4')
            r = rate_pct / Decimal('100')
            for m_date in milestones:
                t_years = Decimal(str(max((min(m_date, maturity_date) - start_date).days, 0) / 365.0))
                factor = Decimal(str((1 + float(r / n)) ** (float(n) * float(t_years))))
                val = _q2(principal * factor)
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'CONTRACTUAL', 'DEMO_CONTRACTUAL_HISTORY', 'DEMO_CONTRACTUAL_HISTORY',
                    notes='Contractual deposit accrual snapshot',
                )
                latest_value = val

        elif category == 'equity':
            det = h_def['details']
            init_qty = h_def['initial_qty']
            buy_price = h_def['buy_price']
            extra_qty = h_def.get('extra_qty', Decimal('0'))
            sell_qty = h_def.get('sell_qty', Decimal('0'))
            fees = det.get('brokerage_fees', Decimal('45.00'))
            taxes = det.get('statutory_taxes', Decimal('18.50'))
            net_qty = init_qty + extra_qty - sell_qty

            avg_price = buy_price
            if extra_qty > 0 and anchor_price:
                mid_price = _q2((buy_price + anchor_price) / Decimal('2'))
                avg_price = _q2(((init_qty * buy_price) + (extra_qty * mid_price)) / (init_qty + extra_qty))

            EquityDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'company_name': instrument.name if instrument else display_name,
                    'symbol': det['symbol'],
                    'exchange': det.get('exchange', 'NSE'),
                    'isin': instrument.isin or '' if instrument else '',
                    'quantity': _q4(net_qty),
                    'average_buy_price': _q4(avg_price),
                    'purchase_date': start_date,
                    'brokerage_fees': fees,
                    'statutory_taxes': taxes,
                },
            )

            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                init_qty, buy_price, init_qty * buy_price, fees=fees, taxes=taxes,
                notes=f"Initial NSE buy {det['symbol']}",
            )
            initial_capital = (init_qty * buy_price) + fees + taxes

            mid_date = start_date + timedelta(days=max((effective_target - start_date).days // 2, 1))
            if extra_qty > 0 and mid_date < effective_target:
                add_price = _q2((buy_price + (anchor_price or buy_price)) / Decimal('2'))
                stats['transactions_created'] += cls._record_tx_idempotent(
                    inv, portfolio, user, 'BUY', mid_date,
                    extra_qty, add_price, extra_qty * add_price, fees=fees, taxes=taxes,
                    notes=f"Accumulation buy {det['symbol']}",
                )
                initial_capital += (extra_qty * add_price) + fees + taxes

            if sell_qty > 0 and mid_date < effective_target:
                sell_price = _q2((buy_price + (anchor_price or buy_price)) / Decimal('2'))
                stats['transactions_created'] += cls._record_tx_idempotent(
                    inv, portfolio, user, 'SELL', mid_date,
                    sell_qty, sell_price, sell_qty * sell_price, fees=fees, taxes=taxes,
                    notes=f"Partial profit booking {det['symbol']}",
                )

            div_date = start_date + timedelta(days=min(120, max((effective_target - start_date).days // 3, 1)))
            if div_date < effective_target:
                div_amt = _q2(init_qty * Decimal('12.50'))
                stats['transactions_created'] += cls._record_tx_idempotent(
                    inv, portfolio, user, 'DIVIDEND', div_date,
                    Decimal('0'), Decimal('0'), div_amt, notes=f"Annual dividend {det['symbol']}",
                )

            live = cls._resolve_live_price_if_available(instrument)
            end_unit_price = live[0] if live else (anchor_price or buy_price)
            for idx, m_date in enumerate(milestones):
                ratio = idx / max(len(milestones) - 1, 1)
                interp = float(buy_price) + (float(end_unit_price) - float(buy_price)) * ratio
                wave = 1.0 + _deterministic_wave(det['symbol'], idx, len(milestones), amplitude=0.04)
                px = end_unit_price if m_date == effective_target else _q2(Decimal(str(max(interp * wave, 1.0))))
                held = init_qty
                if m_date >= mid_date and mid_date < effective_target:
                    held = init_qty + extra_qty - sell_qty
                val = _q2(held * px)
                src = live[1] if (m_date == effective_target and live) else 'DEMO_MARKET_HISTORY'
                prov = src if (m_date == effective_target and live) else 'DEMO_MARKET_HISTORY'
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'MARKET_PRICE', src, prov,
                    notes=f"Equity valuation @ {px}/sh",
                )
                latest_value = val

        elif category == 'mutual_funds':
            det = h_def['details']
            init_units = h_def['initial_units']
            buy_nav = h_def['buy_nav']
            is_sip = h_def.get('is_sip', False)
            sip_months = h_def.get('sip_months', 0)
            sip_units_each = h_def.get('sip_units_each', Decimal('0'))

            total_units = init_units + (Decimal(str(sip_months)) * sip_units_each if is_sip else Decimal('0'))
            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                init_units, buy_nav, init_units * buy_nav, notes='Initial mutual fund allotment',
            )
            initial_capital = init_units * buy_nav
            live = cls._resolve_live_price_if_available(instrument)
            end_nav = live[0] if live else (anchor_price or buy_nav)

            sip_events: List[Tuple[date, Decimal]] = []
            if is_sip and sip_months > 0 and sip_units_each > 0:
                actual_sips = 0
                for s_idx in range(1, sip_months + 1):
                    s_date = start_date + timedelta(days=30 * s_idx)
                    if s_date >= effective_target:
                        break
                    frac = s_idx / max(sip_months + 1, 1)
                    s_nav = _q4(buy_nav + (end_nav - buy_nav) * Decimal(str(frac)))
                    stats['transactions_created'] += cls._record_tx_idempotent(
                        inv, portfolio, user, 'BUY', s_date,
                        sip_units_each, s_nav, sip_units_each * s_nav,
                        notes=f'Monthly SIP installment #{s_idx}',
                    )
                    initial_capital += sip_units_each * s_nav
                    sip_events.append((s_date, sip_units_each))
                    actual_sips += 1
                total_units = init_units + (Decimal(str(actual_sips)) * sip_units_each)

            MutualFundDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'amc_name': inst_def.get('amc', 'AMC') if inst_def else 'AMC',
                    'scheme_name': instrument.name if instrument else display_name,
                    'plan': det.get('plan', 'DIRECT'),
                    'option': det.get('option', 'GROWTH'),
                    'folio_number': det['folio_number'],
                    'units': _q4(total_units),
                    'average_purchase_nav': _q4(initial_capital / total_units) if total_units > 0 else buy_nav,
                    'purchase_date': start_date,
                    'is_sip': is_sip,
                    'sip_amount': _q2(sip_units_each * buy_nav) if is_sip else None,
                    'sip_frequency': 'MONTHLY' if is_sip else '',
                },
            )

            for idx, m_date in enumerate(milestones):
                ratio = idx / max(len(milestones) - 1, 1)
                interp = float(buy_nav) + (float(end_nav) - float(buy_nav)) * ratio
                wave = 1.0 + _deterministic_wave(instrument.symbol if instrument else display_name, idx, len(milestones), amplitude=0.025)
                nav = end_nav if m_date == effective_target else _q4(Decimal(str(max(interp * wave, 1.0))))
                held_units = init_units + sum(
                    u for s_d, u in sip_events if s_d <= m_date
                )
                val = _q2(held_units * nav)
                src = live[1] if (m_date == effective_target and live) else 'DEMO_MARKET_HISTORY'
                prov = src if (m_date == effective_target and live) else 'DEMO_MARKET_HISTORY'
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'NAV', src, prov,
                    notes=f"Mutual fund valuation @ NAV {nav}",
                )
                latest_value = val

        elif category == 'gold':
            det = h_def['details']
            grams = h_def['weight_grams']
            purity = h_def['purity_karat']
            buy_per_g = h_def['buy_per_gram']
            making = det.get('making_charges', Decimal('0'))
            gst = det.get('gst_amount', Decimal('0'))
            base_cost = grams * buy_per_g
            initial_capital = base_cost + making + gst

            GoldDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'item_name': det['item_name'],
                    'gold_type': h_def['gold_type'],
                    'weight_grams': grams,
                    'purity_karat': purity,
                    'purchase_price': buy_per_g,
                    'purchase_date': start_date,
                    'making_charges': making,
                    'gst_amount': gst,
                    'sgb_series': det.get('sgb_series', ''),
                    'coupon_rate_pct': h_def.get('coupon_rate_pct'),
                },
            )
            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                grams, buy_per_g, base_cost, fees=making, taxes=gst,
                notes=f"Gold acquisition ({h_def['gold_type']})",
            )

            spot_24k = Decimal('7850.00')
            end_rate_per_g = spot_24k * (purity / Decimal('24.0'))
            provenance = 'DEMO_CONTRACTUAL_HISTORY' if h_def['gold_type'] == 'SGB' else 'DEMO_MANUAL_HISTORY'
            val_method = 'CONTRACTUAL' if h_def['gold_type'] == 'SGB' else 'MANUAL'
            for idx, m_date in enumerate(milestones):
                ratio = idx / max(len(milestones) - 1, 1)
                rate_g = _q2(buy_per_g + (end_rate_per_g - buy_per_g) * Decimal(str(ratio)))
                val = _q2(grams * rate_g)
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, val_method, provenance, provenance,
                    notes=f"Gold valuation @ {rate_g}/g ({purity}K)",
                )
                latest_value = val

        elif category == 'real_estate':
            det = h_def['details']
            p_price = h_def['purchase_price']
            est_cur = h_def['estimated_current_value']
            pct = h_def['ownership_percentage']
            stamp = det.get('stamp_duty', Decimal('0'))
            reg = det.get('registration_charges', Decimal('0'))
            share_ratio = pct / Decimal('100')
            initial_capital = (p_price + stamp + reg) * share_ratio
            end_share_val = est_cur * share_ratio

            RealEstateDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'property_name': det['property_name'],
                    'property_type': det['property_type'],
                    'city': det['city'],
                    'state': det['state'],
                    'area': det['area'],
                    'area_unit': det['area_unit'],
                    'ownership_percentage': pct,
                    'purchase_price': p_price,
                    'acquisition_date': start_date,
                    'stamp_duty': stamp,
                    'registration_charges': reg,
                    'monthly_rental_income': h_def['monthly_rental_income'],
                    'estimated_current_value': est_cur,
                    'valuation_date': effective_target,
                    'valuation_source': 'APPRAISAL',
                },
            )
            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                Decimal('1'), p_price * share_ratio, p_price * share_ratio,
                fees=reg * share_ratio, taxes=stamp * share_ratio,
                notes=f"Property acquisition ({det['city']}, {det['state']})",
            )

            for idx, m_date in enumerate(milestones):
                ratio = idx / max(len(milestones) - 1, 1)
                base_val = p_price * share_ratio
                val = _q2(base_val + (end_share_val - base_val) * Decimal(str(ratio)))
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'APPRAISAL', 'DEMO_MANUAL_HISTORY', 'DEMO_MANUAL_HISTORY',
                    notes='Property appraisal valuation snapshot',
                )
                latest_value = val

        elif category == 'crypto':
            det = h_def['details']
            init_qty = h_def['initial_qty']
            buy_price = h_def['buy_price']
            extra_qty = h_def.get('extra_qty', Decimal('0'))
            net_fees = det.get('network_fees', Decimal('250.00'))
            mid_date = start_date + timedelta(days=max((effective_target - start_date).days // 2, 1))
            has_extra = extra_qty > 0 and mid_date < effective_target
            net_qty = init_qty + (extra_qty if has_extra else Decimal('0'))

            CryptoDetail.objects.using('default').get_or_create(
                investment=inv,
                defaults={
                    'token_name': instrument.name if instrument else display_name,
                    'symbol': det['symbol'],
                    'network': det['network'],
                    'quantity': net_qty,
                    'purchase_price_per_token': buy_price,
                    'purchase_date': start_date,
                    'wallet_type': det.get('wallet_type', 'HARDWARE'),
                    'exchange_name': det.get('exchange_name', 'CoinDCX'),
                    'network_fees': net_fees,
                },
            )

            stats['transactions_created'] += cls._record_tx_idempotent(
                inv, portfolio, user, 'INITIAL_PURCHASE', start_date,
                init_qty, buy_price, init_qty * buy_price, fees=net_fees,
                notes=f"Initial {det['symbol']} purchase",
            )
            initial_capital = (init_qty * buy_price) + net_fees

            if has_extra:
                add_px = _q2((buy_price + (anchor_price or buy_price)) / Decimal('2'))
                stats['transactions_created'] += cls._record_tx_idempotent(
                    inv, portfolio, user, 'BUY', mid_date,
                    extra_qty, add_px, extra_qty * add_px, fees=net_fees,
                    notes=f"DCA {det['symbol']} buy",
                )
                initial_capital += (extra_qty * add_px) + net_fees

            live = cls._resolve_live_price_if_available(instrument)
            end_unit_price = live[0] if live else (anchor_price or buy_price)
            for idx, m_date in enumerate(milestones):
                ratio = idx / max(len(milestones) - 1, 1)
                interp = float(buy_price) + (float(end_unit_price) - float(buy_price)) * ratio
                wave = 1.0 + _deterministic_wave(det['symbol'], idx, len(milestones), amplitude=0.07)
                px = end_unit_price if m_date == effective_target else _q2(Decimal(str(max(interp * wave, 1.0))))
                held = init_qty + (extra_qty if (has_extra and m_date >= mid_date) else Decimal('0'))
                val = _q2(held * px)
                src = live[1] if (m_date == effective_target and live) else 'DEMO_MARKET_HISTORY'
                prov = src if (m_date == effective_target and live) else 'DEMO_MARKET_HISTORY'
                stats['valuations_created'] += cls._record_valuation_idempotent(
                    inv, user, m_date, val, 'MARKET_PRICE', src, prov,
                    notes=f"Crypto valuation @ {px}",
                )
                latest_value = val

        # Synchronize initial_value / current_value without overwriting newer real valuations
        latest_snap = inv.valuations.order_by('-valuation_date', '-created_at').first()
        inv.initial_value = _q4(initial_capital)
        inv.current_value = latest_snap.amount if latest_snap else _q4(latest_value)
        inv.save(update_fields=['initial_value', 'current_value', 'updated_at'])

        return stats
