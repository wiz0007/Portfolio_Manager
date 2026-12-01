import json
import logging
import urllib.request
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from django.utils import timezone

from apps.analytics.models.fx import FXRate

logger = logging.getLogger(__name__)

# Fallback reference exchange rates for test/offline environments
FALLBACK_RATES: Dict[str, Dict[str, Decimal]] = {
    'USD': {
        'INR': Decimal('84.500000'),
        'EUR': Decimal('0.920000'),
        'GBP': Decimal('0.790000'),
    },
    'EUR': {
        'INR': Decimal('91.850000'),
        'USD': Decimal('1.087000'),
        'GBP': Decimal('0.858000'),
    },
    'GBP': {
        'INR': Decimal('107.000000'),
        'USD': Decimal('1.266000'),
        'EUR': Decimal('1.165000'),
    },
}


class FXIngestionService:
    """
    Ingests authoritative foreign exchange rates and persists them into FXRate.
    Supports external API fetching with graceful fallback for offline/test environments.
    """

    @classmethod
    def ingest_rates(
        cls,
        base_currency: str = 'USD',
        quote_currencies: Optional[List[str]] = None,
        as_of_date: Optional[date] = None,
        source: str = 'FRANKFURTER',
    ) -> Dict[str, Any]:
        target_date = as_of_date or timezone.now().date()
        base = base_currency.upper().strip()
        targets = [q.upper().strip() for q in (quote_currencies or ['INR', 'EUR', 'GBP']) if q.upper().strip() != base]

        rates_data: Dict[str, Decimal] = {}
        fetch_source = source

        # Attempt to fetch live rates from public Frankfurter API
        try:
            symbols = ','.join(targets)
            date_str = target_date.isoformat() if as_of_date else 'latest'
            url = f"https://api.frankfurter.app/{date_str}?from={base}&to={symbols}"
            req = urllib.request.Request(url, headers={'User-Agent': 'PortfolioManager-FX/1.0'})
            with urllib.request.urlopen(req, timeout=3) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode('utf-8'))
                    api_rates = data.get('rates', {})
                    for sym, r in api_rates.items():
                        rates_data[sym] = Decimal(str(r))
                    fetch_source = f"{source}_API"
        except Exception as e:
            logger.info("FX API fetch unavailable or timed out (%s), using reference rates.", str(e))
            fetch_source = f"{source}_REFERENCE"
            if base in FALLBACK_RATES:
                for target in targets:
                    if target in FALLBACK_RATES[base]:
                        rates_data[target] = FALLBACK_RATES[base][target]

        created_count = 0
        updated_count = 0

        for quote, rate_val in rates_data.items():
            _rate_obj, created = FXRate.objects.update_or_create(
                base_currency=base,
                quote_currency=quote,
                effective_date=target_date,
                defaults={
                    'rate': rate_val,
                    'source': fetch_source,
                    'is_published': True,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        return {
            'base_currency': base,
            'effective_date': target_date.isoformat(),
            'rates_ingested': len(rates_data),
            'created': created_count,
            'updated': updated_count,
            'source': fetch_source,
        }
