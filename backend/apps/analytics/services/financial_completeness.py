"""Authoritative financial completeness, valuation classification, and FX conversion policy contract."""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Dict, Iterable, Optional, Set, Tuple

from django.db.models import Exists, OuterRef, Q

from apps.analytics.services.financial_math import quantize_currency, to_decimal
from apps.analytics.services.fx_service import FXConversionService
from apps.assets.models.valuations import InvestmentValuation


class FinancialCompletenessService:
    """
    Single source of truth for classifying holdings, resolving FX conversions via the
    shared FXConversionService freshness policy (default 7 days), and computing
    unambiguous completeness metadata across user, portfolio, and platform reporting.
    """

    VALUATION_MISSING = 'MISSING_VALUATION'
    VALUATION_UNVERIFIED = 'UNVERIFIED'
    VALUATION_VERIFIED = 'VERIFIED'

    FX_SAME_CURRENCY = 'SAME_CURRENCY'
    FX_EXACT = 'EXACT'
    FX_STALE = 'STALE'
    FX_MISSING = 'MISSING_FX'

    STATUS_NO_HOLDINGS = 'NO_HOLDINGS'
    STATUS_COMPLETE = 'COMPLETE'
    STATUS_PARTIAL_VALUATION = 'PARTIAL_VALUATION'
    STATUS_PARTIAL_FX = 'PARTIAL_FX'
    STATUS_PARTIAL_DATA = 'PARTIAL_DATA'
    STATUS_STALE_DATA = 'STALE_DATA'

    @staticmethod
    def _has_snapshot_exists() -> Exists:
        return Exists(
            InvestmentValuation.objects.using('default').filter(investment_id=OuterRef('pk'))
        )

    @classmethod
    def missing_valuation_q(cls) -> Q:
        """
        SQL predicate for holdings lacking any usable valuation:
        NULL, negative, or unverified 0.00 (0 without a backing valuation snapshot).
        """
        return Q(current_value__isnull=True) | Q(current_value__lt=0) | (
            Q(current_value=Decimal('0')) & ~cls._has_snapshot_exists()
        )

    @classmethod
    def unverified_valuation_q(cls) -> Q:
        """SQL predicate for holdings with a positive current_value but zero valuation snapshots."""
        return Q(current_value__gt=Decimal('0')) & ~cls._has_snapshot_exists()

    @classmethod
    def incomplete_valuation_q(cls) -> Q:
        """SQL predicate matching any holding without a verified valuation snapshot."""
        return cls.missing_valuation_q() | cls.unverified_valuation_q()

    @staticmethod
    def get_snapshot_investment_ids(inv_ids: Iterable[Any]) -> Set[Any]:
        id_list = list(inv_ids)
        if not id_list:
            return set()
        return set(
            InvestmentValuation.objects.using('default')
            .filter(investment_id__in=id_list)
            .values_list('investment_id', flat=True)
            .distinct()
        )

    @classmethod
    def classify_valuation_state(cls, raw_val: Any, has_snapshot: bool) -> str:
        if raw_val is None:
            return cls.VALUATION_MISSING
        dec_val = to_decimal(raw_val)
        if dec_val < Decimal('0'):
            return cls.VALUATION_MISSING
        if dec_val == Decimal('0') and not has_snapshot:
            return cls.VALUATION_MISSING
        if not has_snapshot and dec_val > Decimal('0'):
            return cls.VALUATION_UNVERIFIED
        return cls.VALUATION_VERIFIED

    @classmethod
    def normalize_fx_status(cls, raw_status: Optional[str]) -> str:
        if raw_status == 'SAME_CURRENCY':
            return cls.FX_SAME_CURRENCY
        if raw_status == 'EXACT':
            return cls.FX_EXACT
        if raw_status == 'STALE':
            return cls.FX_STALE
        return cls.FX_MISSING

    @classmethod
    def get_rate_cached(
        cls,
        from_currency: str,
        to_currency: str,
        as_of_date: date,
        *,
        rate_cache: Optional[Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]]] = None,
    ) -> Tuple[Optional[Decimal], str]:
        src = (from_currency or to_currency or 'INR').upper().strip()
        dst = (to_currency or 'INR').upper().strip()
        if src == dst:
            return Decimal('1.000000'), cls.FX_SAME_CURRENCY

        key = (src, dst, as_of_date)
        if rate_cache is not None and key in rate_cache:
            return rate_cache[key]

        rate, raw_status = FXConversionService.get_rate(src, dst, as_of_date)
        norm_status = cls.normalize_fx_status(raw_status)
        result = (None, cls.FX_MISSING) if (rate is None or norm_status == cls.FX_MISSING) else (rate, norm_status)
        if rate_cache is not None:
            rate_cache[key] = result
        return result

    @classmethod
    def convert_holding(
        cls,
        raw_amount: Any,
        from_currency: str,
        to_currency: str,
        as_of_date: date,
        *,
        has_snapshot: bool,
        rate_cache: Optional[Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]]] = None,
    ) -> Tuple[Optional[Decimal], str, str]:
        """
        Classify valuation & FX state independently, returning:
        `(converted_amount_or_None, valuation_state, fx_state)`.
        """
        val_state = cls.classify_valuation_state(raw_amount, has_snapshot)
        if val_state == cls.VALUATION_MISSING:
            return None, val_state, cls.FX_SAME_CURRENCY if from_currency == to_currency else cls.FX_MISSING

        rate, fx_state = cls.get_rate_cached(
            from_currency,
            to_currency,
            as_of_date,
            rate_cache=rate_cache,
        )
        if rate is None or fx_state == cls.FX_MISSING:
            return None, val_state, cls.FX_MISSING
        return to_decimal(raw_amount) * rate, val_state, fx_state

    @classmethod
    def resolve_completeness_status(
        cls,
        *,
        in_scope_count: int,
        unverified_count: int,
        missing_valuation_count: int,
        missing_fx_count: int,
        stale_fx_count: int,
    ) -> str:
        if in_scope_count == 0:
            return cls.STATUS_NO_HOLDINGS
        has_val_issue = missing_valuation_count > 0 or unverified_count > 0
        has_fx_issue = missing_fx_count > 0
        if has_val_issue and has_fx_issue:
            return cls.STATUS_PARTIAL_DATA
        if has_val_issue:
            return cls.STATUS_PARTIAL_VALUATION
        if has_fx_issue:
            return cls.STATUS_PARTIAL_FX
        if stale_fx_count > 0:
            return cls.STATUS_STALE_DATA
        return cls.STATUS_COMPLETE


@dataclass
class CompletenessTracker:
    """Mutable per-bucket accumulator ensuring uniform Section 5.3 completeness disclosures."""

    total_holdings_count: int = 0
    verified_holdings_count: int = 0
    unverified_valuation_count: int = 0
    missing_valuation_count: int = 0
    missing_fx_count: int = 0
    stale_fx_holdings_count: int = 0
    included_holding_count: int = 0
    excluded_holding_count: int = 0
    total_amount: Decimal = Decimal('0.00')
    missing_fx_currencies: Set[str] = field(default_factory=set)
    stale_fx_currencies: Set[str] = field(default_factory=set)

    def add_holding(
        self,
        *,
        raw_amount: Any,
        from_currency: str,
        reporting_currency: str,
        as_of_date: date,
        has_snapshot: bool,
        rate_cache: Dict[Tuple[str, str, date], Tuple[Optional[Decimal], str]],
    ) -> Tuple[Optional[Decimal], str, str]:
        self.total_holdings_count += 1
        src = (from_currency or reporting_currency or 'INR').upper().strip()
        converted, val_state, fx_state = FinancialCompletenessService.convert_holding(
            raw_amount,
            src,
            reporting_currency,
            as_of_date,
            has_snapshot=has_snapshot,
            rate_cache=rate_cache,
        )

        if val_state == FinancialCompletenessService.VALUATION_MISSING:
            self.missing_valuation_count += 1
            self.excluded_holding_count += 1
            return None, val_state, fx_state

        if val_state == FinancialCompletenessService.VALUATION_UNVERIFIED:
            self.unverified_valuation_count += 1
        else:
            self.verified_holdings_count += 1

        if fx_state == FinancialCompletenessService.FX_MISSING or converted is None:
            self.missing_fx_count += 1
            self.excluded_holding_count += 1
            self.missing_fx_currencies.add(src)
            return None, val_state, fx_state

        if fx_state == FinancialCompletenessService.FX_STALE:
            self.stale_fx_holdings_count += 1
            self.stale_fx_currencies.add(src)

        self.included_holding_count += 1
        self.total_amount += converted
        return converted, val_state, fx_state

    @property
    def valuation_status(self) -> str:
        return FinancialCompletenessService.resolve_completeness_status(
            in_scope_count=self.total_holdings_count,
            unverified_count=self.unverified_valuation_count,
            missing_valuation_count=self.missing_valuation_count,
            missing_fx_count=self.missing_fx_count,
            stale_fx_count=self.stale_fx_holdings_count,
        )

    @property
    def is_complete(self) -> bool:
        return self.valuation_status in (
            FinancialCompletenessService.STATUS_COMPLETE,
            FinancialCompletenessService.STATUS_NO_HOLDINGS,
        )

    @property
    def fx_freshness_status(self) -> str:
        if self.missing_fx_count > 0:
            return 'MISSING'
        if self.stale_fx_holdings_count > 0:
            return 'STALE'
        if self.total_holdings_count == 0:
            return 'NOT_APPLICABLE'
        return 'EXACT'

    def to_metadata(self, *, reporting_currency: str, as_of_date: date) -> Dict[str, Any]:
        status = self.valuation_status
        return {
            'total_holdings_count': self.total_holdings_count,
            'verified_holdings_count': self.verified_holdings_count,
            'unverified_valuation_count': self.unverified_valuation_count,
            'missing_valuation_count': self.missing_valuation_count,
            'missing_fx_count': self.missing_fx_count,
            'unconverted_holdings_count': self.missing_fx_count,
            'stale_fx_holdings_count': self.stale_fx_holdings_count,
            'included_holding_count': self.included_holding_count,
            'excluded_holding_count': self.excluded_holding_count,
            'missing_fx_currencies': sorted(self.missing_fx_currencies),
            'stale_fx_currencies': sorted(self.stale_fx_currencies),
            'fx_freshness_status': self.fx_freshness_status,
            'reporting_currency': reporting_currency,
            'as_of_date': as_of_date.isoformat(),
            'valuation_status': status,
            'is_complete': status in (
                FinancialCompletenessService.STATUS_COMPLETE,
                FinancialCompletenessService.STATUS_NO_HOLDINGS,
            ),
            'calculated_amount': str(quantize_currency(self.total_amount)),
        }
