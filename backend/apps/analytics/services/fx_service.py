import bisect
import logging
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from apps.analytics.models.fx import FXRate

logger = logging.getLogger(__name__)

FOUR_PLACES = Decimal('0.0001')
SIX_PLACES = Decimal('0.000001')
MAX_STALENESS_DAYS = 7


class FXConversionService:
    """
    Authoritative FX Conversion Engine supporting direct, inverse, and cross-currency rates
    with explicit staleness tracking and missing-rate detection.
    """

    @classmethod
    def get_rate(
        cls,
        from_currency: str,
        to_currency: str,
        as_of_date: date,
        max_staleness_days: int = MAX_STALENESS_DAYS,
    ) -> Tuple[Optional[Decimal], str]:
        """
        Resolves effective exchange rate to convert 1 unit of `from_currency` into `to_currency`.
        Returns (rate, status) where status is one of:
        - 'SAME_CURRENCY'
        - 'EXACT' (effective on as_of_date)
        - 'STALE' (effective earlier within max_staleness_days)
        - 'MISSING' (no rate found)
        """
        from_c = (from_currency or '').upper().strip()
        to_c = (to_currency or '').upper().strip()

        if not from_c or not to_c:
            return None, 'MISSING'

        if from_c == to_c:
            return Decimal('1.000000'), 'SAME_CURRENCY'

        # 1. Direct pair lookup: 1 from_c = rate to_c
        direct = FXRate.objects.filter(
            base_currency=from_c,
            quote_currency=to_c,
            effective_date__lte=as_of_date,
            is_published=True,
        ).order_by('-effective_date').first()

        if direct:
            age_days = (as_of_date - direct.effective_date).days
            if age_days <= max_staleness_days:
                status = 'EXACT' if age_days == 0 else 'STALE'
                return direct.rate.quantize(SIX_PLACES, rounding=ROUND_HALF_UP), status

        # 2. Inverse pair lookup: 1 to_c = inv_rate from_c => 1 from_c = (1 / inv_rate) to_c
        inverse = FXRate.objects.filter(
            base_currency=to_c,
            quote_currency=from_c,
            effective_date__lte=as_of_date,
            is_published=True,
        ).order_by('-effective_date').first()

        if inverse and inverse.rate > Decimal('0'):
            age_days = (as_of_date - inverse.effective_date).days
            if age_days <= max_staleness_days:
                status = 'EXACT' if age_days == 0 else 'STALE'
                rate = (Decimal('1') / inverse.rate).quantize(SIX_PLACES, rounding=ROUND_HALF_UP)
                return rate, status

        # 3. Triangulation via USD if neither currency is USD
        if from_c != 'USD' and to_c != 'USD':
            rate_from_usd, status_from = cls.get_rate(from_c, 'USD', as_of_date, max_staleness_days)
            rate_usd_to, status_to = cls.get_rate('USD', to_c, as_of_date, max_staleness_days)

            if rate_from_usd and rate_usd_to:
                combined_rate = (rate_from_usd * rate_usd_to).quantize(SIX_PLACES, rounding=ROUND_HALF_UP)
                status = 'EXACT' if (status_from == 'EXACT' and status_to == 'EXACT') else 'STALE'
                return combined_rate, status

        return None, 'MISSING'

    @classmethod
    def build_rate_lookup(
        cls,
        currencies: Iterable[str],
        to_currency: str,
        start_date: date,
        end_date: date,
        max_staleness_days: int = MAX_STALENESS_DAYS,
    ) -> Callable[[str, date], Tuple[Optional[Decimal], str]]:
        """
        Preload FXRate rows once for a reporting date range and return an O(log R)
        in-memory rate lookup preserving direct, inverse, USD-triangulated, and
        staleness semantics without N+1 SQL queries.
        """
        dst_c = (to_currency or 'INR').upper().strip()
        norm_currencies = {str(c).upper().strip() for c in currencies if c}
        non_dst = norm_currencies - {dst_c}
        if not non_dst or not dst_c:
            return lambda from_c, d: (
                (Decimal('1.000000'), 'SAME_CURRENCY')
                if (from_c or '').upper().strip() == dst_c
                else (None, 'MISSING')
            )

        pair_pool = norm_currencies | {dst_c, 'USD'}
        min_date = start_date - timedelta(days=max_staleness_days)
        series_map: Dict[Tuple[str, str], Tuple[List[date], List[Decimal]]] = {}
        rows = (
            FXRate.objects.filter(
                is_published=True,
                effective_date__gte=min_date,
                effective_date__lte=end_date,
                base_currency__in=pair_pool,
                quote_currency__in=pair_pool,
            )
            .order_by('effective_date')
            .values_list('base_currency', 'quote_currency', 'effective_date', 'rate')
        )
        for base_c, quote_c, eff_d, rate_val in rows:
            key = (base_c.upper().strip(), quote_c.upper().strip())
            bucket = series_map.get(key)
            if bucket is None:
                bucket = ([], [])
                series_map[key] = bucket
            dates_list, rates_list = bucket
            if dates_list and dates_list[-1] == eff_d:
                rates_list[-1] = rate_val
            else:
                dates_list.append(eff_d)
                rates_list.append(rate_val)

        memo: Dict[Tuple[str, date], Tuple[Optional[Decimal], str]] = {}

        def _lookup_pair(from_c: str, target_c: str, d: date, *, allow_triangulate: bool) -> Tuple[Optional[Decimal], str]:
            if from_c == target_c:
                return Decimal('1.000000'), 'SAME_CURRENCY'

            direct_bucket = series_map.get((from_c, target_c))
            if direct_bucket is not None:
                d_dates, d_rates = direct_bucket
                pos = bisect.bisect_right(d_dates, d) - 1
                if pos >= 0:
                    age_days = (d - d_dates[pos]).days
                    if age_days <= max_staleness_days:
                        status = 'EXACT' if age_days == 0 else 'STALE'
                        return d_rates[pos].quantize(SIX_PLACES, rounding=ROUND_HALF_UP), status

            inv_bucket = series_map.get((target_c, from_c))
            if inv_bucket is not None:
                i_dates, i_rates = inv_bucket
                pos = bisect.bisect_right(i_dates, d) - 1
                if pos >= 0 and i_rates[pos] > Decimal('0'):
                    age_days = (d - i_dates[pos]).days
                    if age_days <= max_staleness_days:
                        status = 'EXACT' if age_days == 0 else 'STALE'
                        inv_rate = (Decimal('1') / i_rates[pos]).quantize(SIX_PLACES, rounding=ROUND_HALF_UP)
                        return inv_rate, status

            if allow_triangulate and from_c != 'USD' and target_c != 'USD':
                r_from, st_from = _lookup_pair(from_c, 'USD', d, allow_triangulate=False)
                r_to, st_to = _lookup_pair('USD', target_c, d, allow_triangulate=False)
                if r_from is not None and r_to is not None:
                    combined = (r_from * r_to).quantize(SIX_PLACES, rounding=ROUND_HALF_UP)
                    status = 'EXACT' if (st_from == 'EXACT' and st_to == 'EXACT') else 'STALE'
                    return combined, status

            return None, 'MISSING'

        def get_rate_for(from_currency: str, as_of_date: date) -> Tuple[Optional[Decimal], str]:
            src_c = (from_currency or '').upper().strip()
            if not src_c:
                return None, 'MISSING'
            if src_c == dst_c:
                return Decimal('1.000000'), 'SAME_CURRENCY'
            cache_key = (src_c, as_of_date)
            cached = memo.get(cache_key)
            if cached is None:
                cached = _lookup_pair(src_c, dst_c, as_of_date, allow_triangulate=True)
                memo[cache_key] = cached
            return cached

        return get_rate_for

    @classmethod
    def convert_amount(
        cls,
        amount: Optional[Decimal],
        from_currency: str,
        to_currency: str,
        as_of_date: date,
        max_staleness_days: int = MAX_STALENESS_DAYS,
    ) -> Tuple[Optional[Decimal], Optional[Decimal], str]:
        """
        Converts financial amount from `from_currency` to `to_currency` as of `as_of_date`.
        Returns:
            (converted_amount, rate_used, status)
        If status is 'MISSING', returns (None, None, 'MISSING').
        Never fabricates a conversion or substitutes unconverted native amounts as base currency.
        """
        if amount is None:
            return None, None, 'MISSING'

        rate, status = cls.get_rate(from_currency, to_currency, as_of_date, max_staleness_days)
        if rate is None:
            return None, None, 'MISSING'

        converted = (amount * rate).quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
        return converted, rate, status
