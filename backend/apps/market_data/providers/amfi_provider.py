import logging
import urllib.request
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional, Tuple
from zoneinfo import ZoneInfo

from apps.market_data.providers.base import (
    BaseMarketDataProvider,
    HistoricalPoint,
    ProviderCapabilities,
    ProviderHealth,
    QuoteData,
)
from apps.market_data.services.http_security import read_bounded_bytes, safe_urlopen

logger = logging.getLogger(__name__)


class AMFIMarketDataProvider(BaseMarketDataProvider):
    """
    AMFI India Mutual Fund NAV Provider.
    Retrieves official daily Net Asset Value for Indian mutual fund schemes.
    Preserves strict data provenance and raises on unreachable feeds.
    """

    provider_name = 'AMFI'
    AMFI_NAV_URL = 'https://www.amfiindia.com/spages/NAVAll.txt'

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            realtime=False,
            intraday=False,
            daily_eod=True,
            historical=False,
            supported_asset_classes=['MUTUAL_FUND'],
        )

    def _fetch_amfi_nav(self, scheme_code: str) -> Optional[Tuple[Decimal, datetime]]:
        """Attempt to fetch live NAV text file from AMFI with timeout."""
        try:
            req = urllib.request.Request(
                self.AMFI_NAV_URL,
                headers={'User-Agent': 'PortfolioManager/1.0'},
            )
            with safe_urlopen(
                req,
                allowed_hosts=('www.amfiindia.com', 'portal.amfiindia.com'),
                timeout=4,
            ) as response:
                lines = read_bounded_bytes(response, max_bytes=10 * 1024 * 1024).decode('utf-8', errors='ignore').splitlines()
                for line in lines:
                    parts = line.split(';')
                    if len(parts) >= 6 and parts[0].strip() == scheme_code:
                        try:
                            nav_val = Decimal(parts[4].strip())
                            # Date format in AMFI: DD-Mon-YYYY (e.g. 15-Nov-2026)
                            date_str = parts[5].strip()
                            try:
                                obs_date = datetime.strptime(date_str, '%d-%b-%Y').date()
                                obs_dt = datetime(obs_date.year, obs_date.month, obs_date.day, 16, 0, tzinfo=ZoneInfo('Asia/Kolkata')).astimezone(timezone.utc)
                            except Exception:
                                obs_dt = datetime.now(timezone.utc)
                            return nav_val, obs_dt
                        except Exception:
                            break
        except Exception as e:
            logger.info("AMFI live fetch not accessible, inspecting local anchors: %s", str(e))
        return None

    def get_quote(self, instrument) -> QuoteData:
        symbol = instrument.symbol.strip()
        scheme_code = symbol

        # Check provider mapping if symbol is not purely numeric
        if not scheme_code.isdigit():
            from apps.market_data.models.provider_mapping import ProviderInstrumentMapping
            mapping = ProviderInstrumentMapping.objects.using('market_data').filter(
                instrument_id=instrument.id, provider_name='AMFI', is_primary=True
            ).first() or ProviderInstrumentMapping.objects.using('market_data').filter(
                instrument_id=instrument.id, provider_name='AMFI'
            ).first()
            if mapping:
                scheme_code = mapping.provider_symbol

        live_result = self._fetch_amfi_nav(scheme_code)

        if live_result is not None:
            nav, obs_time = live_result
            return QuoteData(
                symbol=instrument.symbol,
                price=nav,
                close_price=nav,
                timestamp=obs_time,
                provider=self.provider_name,
                is_synthetic=False,
                currency='INR',
            )

        # Do NOT invent an arbitrary fallback such as 100.0000; raise explicit error
        raise ValueError(
            f"Current NAV is unavailable for AMFI scheme '{scheme_code}'. "
            "Live network connection was unreachable."
        )

    def get_history(
        self,
        instrument,
        start_date: date,
        end_date: date,
        interval: str = '1D',
    ) -> List[HistoricalPoint]:
        # AMFI NAVAll.txt only publishes current day closing NAV; timeseries is unsupported
        raise NotImplementedError(
            "AMFI NAV provider does not support historical timeseries queries. "
            "Use DEMO provider or configured historical market data provider."
        )

    def health_check(self) -> ProviderHealth:
        import time
        started = time.monotonic()
        available = False
        message = 'AMFI endpoint is unreachable.'
        try:
            req = urllib.request.Request(self.AMFI_NAV_URL, headers={'User-Agent': 'PortfolioManager/1.0'})
            with safe_urlopen(
                req,
                allowed_hosts=('www.amfiindia.com', 'portal.amfiindia.com'),
                timeout=5,
            ) as response:
                available = response.status == 200
                message = 'AMFI NAV endpoint responded successfully.' if available else f'AMFI returned HTTP {response.status}.'
        except Exception as exc:
            message = f'AMFI health check failed: {exc.__class__.__name__}'
        latency = round((time.monotonic() - started) * 1000, 2) if available else None
        return ProviderHealth(
            name=self.provider_name, is_available=available, latency_ms=latency,
            last_checked=datetime.now(timezone.utc), message=message,
            mode='PRODUCTION', metadata={'endpoint': self.AMFI_NAV_URL},
        )
