"""Shared market-cap classification, Yahoo Finance session, and bulk reference-data helpers."""
import http.cookiejar
import logging
import ssl
import urllib.parse
import urllib.request
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Sequence

from django.db import transaction

from apps.market_data.models.instrument import AssetClass
from apps.market_data.models.reference_data import (
    InstrumentReferenceData,
    MarketCapCategory,
)

logger = logging.getLogger(__name__)

TWO_PLACES = Decimal('0.01')

# INR-denominated market cap thresholds
EQUITY_LARGE_CAP_MIN_INR = Decimal('750000000000')   # ₹75,000 Cr
EQUITY_MID_CAP_MIN_INR = Decimal('250000000000')     # ₹25,000 Cr
EQUITY_SMALL_CAP_MIN_INR = Decimal('50000000000')    # ₹5,000 Cr

CRYPTO_LARGE_CAP_MIN_INR = Decimal('1000000000000')  # ₹1T (~$12B)
CRYPTO_MID_CAP_MIN_INR = Decimal('300000000000')     # ₹300B
CRYPTO_SMALL_CAP_MIN_INR = Decimal('50000000000')    # ₹50B


def get_ssl_context() -> ssl.SSLContext:
    """Return OS-backed SSLContext when truststore is installed, falling back to stdlib."""
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return ssl.create_default_context()


def classify_market_cap_category(
    asset_class: str,
    market_cap: Optional[Decimal],
    rank: Optional[int] = None,
) -> str:
    """Classify market-cap tier uniformly across equities and cryptocurrencies."""
    if market_cap is None or market_cap <= 0:
        return MarketCapCategory.NOT_APPLICABLE

    ac = str(asset_class or '').upper().strip()
    if ac == AssetClass.EQUITY:
        if rank is not None and rank >= 1:
            if rank <= 100:
                return MarketCapCategory.LARGE_CAP
            if rank <= 250:
                return MarketCapCategory.MID_CAP
            if rank <= 500:
                return MarketCapCategory.SMALL_CAP
            return MarketCapCategory.MICRO_CAP
        if market_cap >= EQUITY_LARGE_CAP_MIN_INR:
            return MarketCapCategory.LARGE_CAP
        if market_cap >= EQUITY_MID_CAP_MIN_INR:
            return MarketCapCategory.MID_CAP
        if market_cap >= EQUITY_SMALL_CAP_MIN_INR:
            return MarketCapCategory.SMALL_CAP
        return MarketCapCategory.MICRO_CAP

    if ac == AssetClass.CRYPTO:
        if market_cap >= CRYPTO_LARGE_CAP_MIN_INR:
            return MarketCapCategory.LARGE_CAP
        if market_cap >= CRYPTO_MID_CAP_MIN_INR:
            return MarketCapCategory.MID_CAP
        if market_cap >= CRYPTO_SMALL_CAP_MIN_INR:
            return MarketCapCategory.SMALL_CAP
        return MarketCapCategory.MICRO_CAP

    return MarketCapCategory.NOT_APPLICABLE


def bulk_upsert_instrument_reference_data(entries: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    """
    Bulk-upsert market_cap, market_cap_category, sector, industry, and details
    on 'default' DB in minimal queries without overwriting populated curated fields.
    """
    if not entries:
        return {'created': 0, 'updated': 0}

    deduped: Dict[Any, Dict[str, Any]] = {}
    for entry in entries:
        iid = entry.get('instrument_id')
        if iid:
            deduped[iid] = entry
    if not deduped:
        return {'created': 0, 'updated': 0}

    ids = list(deduped.keys())
    with transaction.atomic(using='default'):
        existing_map = {
            row.instrument_id: row
            for row in InstrumentReferenceData.objects.using('default').filter(instrument_id__in=ids)
        }
        to_create: List[InstrumentReferenceData] = []
        to_update: List[InstrumentReferenceData] = []

        for iid, entry in deduped.items():
            raw_mcap = entry.get('market_cap')
            mcap_dec: Optional[Decimal] = None
            if raw_mcap is not None and raw_mcap != '':
                try:
                    parsed = Decimal(str(raw_mcap)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
                    if parsed > 0:
                        mcap_dec = parsed
                except Exception:
                    mcap_dec = None

            tier = entry.get('market_cap_category')
            if not tier and mcap_dec is not None:
                tier = classify_market_cap_category(
                    entry.get('asset_class', AssetClass.EQUITY),
                    mcap_dec,
                    rank=entry.get('rank'),
                )

            sector = str(entry.get('sector') or '').strip()[:128]
            industry = str(entry.get('industry') or '').strip()[:128]
            details_patch = entry.get('details_patch')

            existing = existing_map.get(iid)
            if existing is None:
                details_val = dict(details_patch) if isinstance(details_patch, dict) else {}
                to_create.append(
                    InstrumentReferenceData(
                        instrument_id=iid,
                        sector=sector,
                        industry=industry,
                        market_cap_category=tier or MarketCapCategory.NOT_APPLICABLE,
                        market_cap=mcap_dec,
                        details=details_val,
                    )
                )
            else:
                changed = False
                if mcap_dec is not None and existing.market_cap != mcap_dec:
                    existing.market_cap = mcap_dec
                    changed = True
                if tier and (
                    existing.market_cap_category != tier
                    or existing.market_cap_category == MarketCapCategory.NOT_APPLICABLE
                ):
                    existing.market_cap_category = tier
                    changed = True
                if sector and not existing.sector:
                    existing.sector = sector
                    changed = True
                if industry and not existing.industry:
                    existing.industry = industry
                    changed = True
                if isinstance(details_patch, dict) and details_patch:
                    merged_details = dict(existing.details or {})
                    merged_details.update(details_patch)
                    if merged_details != existing.details:
                        existing.details = merged_details
                        changed = True
                if changed:
                    to_update.append(existing)

        if to_create:
            InstrumentReferenceData.objects.using('default').bulk_create(to_create)
        if to_update:
            InstrumentReferenceData.objects.using('default').bulk_update(
                to_update,
                ['market_cap', 'market_cap_category', 'sector', 'industry', 'details', 'updated_at'],
            )

    return {'created': len(to_create), 'updated': len(to_update)}


class YahooFinanceSession:
    """Cookie + crumb client for Yahoo Finance quote and quoteSummary endpoints."""

    HEADERS = [
        ('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'),
        ('Accept', 'application/json,text/plain,*/*'),
    ]

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self._cj = http.cookiejar.CookieJar()
        from apps.market_data.services.http_security import _RestrictedRedirectHandler

        self._opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=get_ssl_context()),
            _RestrictedRedirectHandler(
                allowed_hosts=('fc.yahoo.com', 'query1.finance.yahoo.com', 'query2.finance.yahoo.com', 'finance.yahoo.com'),
                allow_redirects=True,
            ),
            urllib.request.HTTPCookieProcessor(self._cj),
        )
        self._opener.addheaders = list(self.HEADERS)
        self._crumb: Optional[str] = None

    def ensure_crumb(self) -> str:
        from apps.market_data.services.http_security import read_bounded_bytes

        if self._crumb:
            return self._crumb
        try:
            with self._opener.open('https://fc.yahoo.com', timeout=self.timeout) as resp:
                read_bounded_bytes(resp, max_bytes=512 * 1024)
        except Exception:
            # fc.yahoo.com commonly returns 404 after setting the consent cookie
            pass
        with self._opener.open(
            'https://query1.finance.yahoo.com/v1/test/getcrumb',
            timeout=self.timeout,
        ) as resp:
            crumb = read_bounded_bytes(resp, max_bytes=4096).decode('utf-8').strip()
        if not crumb:
            raise RuntimeError('Failed to obtain Yahoo Finance session crumb')
        self._crumb = crumb
        return crumb

    def fetch_batch_quotes(self, symbols: Sequence[str], chunk_size: int = 50) -> Dict[str, Dict[str, Any]]:
        """Fetch quote objects (including marketCap) in bounded symbol chunks."""
        from apps.market_data.services.http_security import loads_strict_json, read_bounded_bytes

        if not symbols:
            return {}
        crumb = self.ensure_crumb()
        quotes_by_symbol: Dict[str, Dict[str, Any]] = {}
        for idx in range(0, len(symbols), chunk_size):
            batch = [s for s in symbols[idx:idx + chunk_size] if s]
            if not batch:
                continue
            joined = ','.join(batch)
            url = (
                'https://query1.finance.yahoo.com/v7/finance/quote'
                f'?symbols={urllib.parse.quote(joined, safe=",")}&crumb={urllib.parse.quote(crumb, safe="")}'
            )
            try:
                with self._opener.open(url, timeout=self.timeout) as resp:
                    raw = read_bounded_bytes(resp, max_bytes=5 * 1024 * 1024).decode('utf-8')
                payload = loads_strict_json(raw)
                for row in payload.get('quoteResponse', {}).get('result', []):
                    sym = str(row.get('symbol') or '').upper().strip()
                    if sym:
                        quotes_by_symbol[sym] = row
            except Exception as exc:
                logger.warning('Yahoo batch quote failed for chunk starting at %d: %s', idx, exc)
        return quotes_by_symbol

    def search(self, query: str) -> List[Dict[str, Any]]:
        from apps.market_data.services.http_security import loads_strict_json, read_bounded_bytes

        url = f"https://query1.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(query.strip(), safe='')}"
        with self._opener.open(url, timeout=self.timeout) as resp:
            raw = read_bounded_bytes(resp, max_bytes=2 * 1024 * 1024).decode('utf-8')
        return loads_strict_json(raw).get('quotes', [])

    def fetch_quote_summary(self, symbol: str, modules: Sequence[str]) -> Dict[str, Any]:
        from apps.market_data.services.http_security import loads_strict_json, read_bounded_bytes

        crumb = self.ensure_crumb()
        mods = ','.join(modules)
        url = (
            f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{urllib.parse.quote(str(symbol).strip(), safe='')}"
            f"?modules={urllib.parse.quote(mods, safe=',')}&crumb={urllib.parse.quote(crumb, safe='')}"
        )
        with self._opener.open(url, timeout=self.timeout) as resp:
            raw = read_bounded_bytes(resp, max_bytes=2 * 1024 * 1024).decode('utf-8')
        results = loads_strict_json(raw).get('quoteSummary', {}).get('result') or []
        return results[0] if results else {}
