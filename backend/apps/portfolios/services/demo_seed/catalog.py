"""
Deterministic catalog of canonical demo instruments, FX anchors, and 20 varied
user financial profiles spanning all seven supported asset categories.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List

DEMO_EMAIL_DOMAIN = 'gmail.com'
DEMO_LEGACY_EMAIL_DOMAIN = 'demo.portfoliomanager.local'

# Canonical market instruments shared with genuine users.
DEMO_INSTRUMENT_DEFINITIONS: List[Dict[str, Any]] = [
    # Equities (NSE)
    {'symbol': 'RELIANCE', 'name': 'Reliance Industries Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE002A01018', 'base_price': Decimal('1344.8000')},
    {'symbol': 'TCS', 'name': 'Tata Consultancy Services Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE467B01029', 'base_price': Decimal('2405.0000')},
    {'symbol': 'HDFCBANK', 'name': 'HDFC Bank Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE040A01034', 'base_price': Decimal('813.5000')},
    {'symbol': 'INFY', 'name': 'Infosys Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE009A01021', 'base_price': Decimal('1145.9000')},
    {'symbol': 'ICICIBANK', 'name': 'ICICI Bank Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE090A01021', 'base_price': Decimal('1585.0000')},
    {'symbol': 'SBIN', 'name': 'State Bank of India', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE062A01020', 'base_price': Decimal('1090.5000')},
    {'symbol': 'BHARTIARTL', 'name': 'Bharti Airtel Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE397D01024', 'base_price': Decimal('1840.0000')},
    {'symbol': 'ITC', 'name': 'ITC Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE154A01025', 'base_price': Decimal('475.5000')},
    {'symbol': 'LT', 'name': 'Larsen & Toubro Ltd', 'asset_class': 'EQUITY', 'product_type': 'EQUITY', 'exchange': 'NSE', 'currency': 'INR', 'isin': 'INE018A01030', 'base_price': Decimal('3550.0000')},
    # Mutual Funds (AMFI / MFAPI)
    {'symbol': '122639', 'scheme_code': '122639', 'name': 'Parag Parikh Flexi Cap Fund - Direct Plan - Growth', 'asset_class': 'MUTUAL_FUND', 'product_type': 'MUTUAL_FUND', 'exchange': 'AMFI', 'currency': 'INR', 'isin': 'INF879O01027', 'provider_name': 'MFAPI', 'provider_symbol': '122639', 'base_price': Decimal('94.2590'), 'amc': 'PPFAS Mutual Fund'},
    {'symbol': '118834', 'scheme_code': '118834', 'name': 'Mirae Asset Large Cap Fund - Direct Plan - Growth Option', 'asset_class': 'MUTUAL_FUND', 'product_type': 'MUTUAL_FUND', 'exchange': 'AMFI', 'currency': 'INR', 'isin': 'INF769K01EZ3', 'provider_name': 'MFAPI', 'provider_symbol': '118834', 'base_price': Decimal('124.5000'), 'amc': 'Mirae Asset Mutual Fund'},
    {'symbol': '119598', 'scheme_code': '119598', 'name': 'SBI Bluechip Fund - Direct Plan - Growth', 'asset_class': 'MUTUAL_FUND', 'product_type': 'MUTUAL_FUND', 'exchange': 'AMFI', 'currency': 'INR', 'isin': 'INF200K01HR2', 'provider_name': 'MFAPI', 'provider_symbol': '119598', 'base_price': Decimal('88.7500'), 'amc': 'SBI Mutual Fund'},
    {'symbol': '120503', 'scheme_code': '120503', 'name': 'Tata Digital India Fund - Direct Plan - Growth', 'asset_class': 'MUTUAL_FUND', 'product_type': 'MUTUAL_FUND', 'exchange': 'AMFI', 'currency': 'INR', 'isin': 'INF277K01HM3', 'provider_name': 'MFAPI', 'provider_symbol': '120503', 'base_price': Decimal('48.9200'), 'amc': 'Tata Mutual Fund'},
    {'symbol': '120716', 'scheme_code': '120716', 'name': 'UTI Nifty 50 Index Fund - Direct Plan - Growth Option', 'asset_class': 'MUTUAL_FUND', 'product_type': 'MUTUAL_FUND', 'exchange': 'AMFI', 'currency': 'INR', 'isin': 'INF789F01X09', 'provider_name': 'MFAPI', 'provider_symbol': '120716', 'base_price': Decimal('178.4500'), 'amc': 'UTI Mutual Fund'},
    {'symbol': '120828', 'scheme_code': '120828', 'name': 'Nippon India Small Cap Fund - Direct Plan - Growth Plan', 'asset_class': 'MUTUAL_FUND', 'product_type': 'MUTUAL_FUND', 'exchange': 'AMFI', 'currency': 'INR', 'isin': 'INF204K01E03', 'provider_name': 'MFAPI', 'provider_symbol': '120828', 'base_price': Decimal('182.3500'), 'amc': 'Nippon India Mutual Fund'},
    # Cryptocurrencies (CoinGecko)
    {'symbol': 'BTC', 'name': 'Bitcoin', 'asset_class': 'CRYPTO', 'product_type': 'CRYPTO', 'exchange': 'CRYPTO', 'currency': 'INR', 'provider_name': 'COINGECKO', 'provider_symbol': 'bitcoin', 'base_price': Decimal('7850000.0000')},
    {'symbol': 'ETH', 'name': 'Ethereum', 'asset_class': 'CRYPTO', 'product_type': 'CRYPTO', 'exchange': 'CRYPTO', 'currency': 'INR', 'provider_name': 'COINGECKO', 'provider_symbol': 'ethereum', 'base_price': Decimal('295000.0000')},
    {'symbol': 'SOL', 'name': 'Solana', 'asset_class': 'CRYPTO', 'product_type': 'CRYPTO', 'exchange': 'CRYPTO', 'currency': 'INR', 'provider_name': 'COINGECKO', 'provider_symbol': 'solana', 'base_price': Decimal('18500.0000')},
    {'symbol': 'LINK', 'name': 'Chainlink', 'asset_class': 'CRYPTO', 'product_type': 'CRYPTO', 'exchange': 'CRYPTO', 'currency': 'INR', 'provider_name': 'COINGECKO', 'provider_symbol': 'chainlink', 'base_price': Decimal('1950.0000')},
    {'symbol': 'ADA', 'name': 'Cardano', 'asset_class': 'CRYPTO', 'product_type': 'CRYPTO', 'exchange': 'CRYPTO', 'currency': 'INR', 'provider_name': 'COINGECKO', 'provider_symbol': 'cardano', 'base_price': Decimal('92.0000')},
    # Commodity anchor (Gold)
    {'symbol': 'GOLD24K', 'name': 'Gold 24K (1g Spot INR)', 'asset_class': 'COMMODITY', 'product_type': 'COMMODITY', 'exchange': 'MCX', 'currency': 'INR', 'base_price': Decimal('7850.0000')},
]

DEMO_FX_ANCHORS: List[Dict[str, Any]] = [
    {'base': 'USD', 'quote': 'INR', 'rate': Decimal('84.500000'), 'source': 'DEMO_FX_REFERENCE'},
    {'base': 'EUR', 'quote': 'INR', 'rate': Decimal('90.200000'), 'source': 'DEMO_FX_REFERENCE'},
    {'base': 'AED', 'quote': 'INR', 'rate': Decimal('23.010000'), 'source': 'DEMO_FX_REFERENCE'},
]


def _cash(
    name: str,
    bank: str,
    acct_type: str,
    balance: float,
    start: date,
    rate: float = 3.5,
    currency: str = 'INR',
    topup: float = 0.0,
) -> Dict[str, Any]:
    return {
        'category': 'cash',
        'asset_type': 'current_account' if acct_type == 'CURRENT' else 'savings_account',
        'display_name': name,
        'currency': currency,
        'valuation_method': 'BANK_BALANCE',
        'start_date': start,
        'initial_amount': Decimal(str(balance)),
        'interest_rate_pct': Decimal(str(rate)),
        'topup_amount': Decimal(str(topup)),
        'details': {
            'bank_name': bank,
            'account_nickname': name,
            'account_type': acct_type,
            'masked_account_number': f"XXXX{(abs(hash(name)) % 9000) + 1000}",
            'interest_rate_pct': Decimal(str(rate)),
        },
    }


def _fd(
    name: str,
    bank: str,
    principal: float,
    start: date,
    rate: float = 7.25,
    tenure_months: int = 36,
    payout_type: str = 'CUMULATIVE',
    senior: bool = False,
    deposit_type: str = 'FIXED_DEPOSIT',
    asset_type: str = 'fixed_deposit',
) -> Dict[str, Any]:
    return {
        'category': 'fixed_income',
        'asset_type': asset_type,
        'display_name': name,
        'currency': 'INR',
        'valuation_method': 'CONTRACTUAL',
        'start_date': start,
        'principal': Decimal(str(principal)),
        'interest_rate_pct': Decimal(str(rate)),
        'tenure_months': tenure_months,
        'payout_type': payout_type,
        'details': {
            'institution_name': bank,
            'deposit_nickname': name,
            'deposit_type': deposit_type,
            'deposit_number': f"FD-{abs(hash(name)) % 899999 + 100000}",
            'compounding_frequency': 'ANNUALLY' if asset_type == 'ppf' else 'QUARTERLY',
            'payout_type': payout_type,
            'is_senior_citizen': senior,
        },
    }


def _bond(
    name: str,
    issuer: str,
    bond_type: str,
    face_value: float,
    qty: int,
    coupon_rate: float,
    start: date,
    maturity: date,
    credit_rating: str = 'AAA',
    asset_type: str = 'corporate_bond',
) -> Dict[str, Any]:
    return {
        'category': 'fixed_income',
        'asset_type': asset_type,
        'display_name': name,
        'currency': 'INR',
        'valuation_method': 'CONTRACTUAL',
        'start_date': start,
        'maturity_date': maturity,
        'face_value': Decimal(str(face_value)),
        'quantity': Decimal(str(qty)),
        'coupon_rate_pct': Decimal(str(coupon_rate)),
        'details': {
            'bond_name': name,
            'issuer_name': issuer,
            'bond_type': bond_type,
            'credit_rating': credit_rating,
            'coupon_frequency': 'SEMI_ANNUALLY',
        },
    }


def _equity(
    symbol: str,
    qty: int,
    buy_price: float,
    start: date,
    extra_qty: int = 0,
    sell_qty: int = 0,
) -> Dict[str, Any]:
    return {
        'category': 'equity',
        'asset_type': 'listed_stock',
        'instrument_symbol': symbol,
        'display_name': f"{symbol} (NSE)",
        'currency': 'INR',
        'valuation_method': 'MARKET_PRICE',
        'start_date': start,
        'initial_qty': Decimal(str(qty)),
        'buy_price': Decimal(str(buy_price)),
        'extra_qty': Decimal(str(extra_qty)),
        'sell_qty': Decimal(str(sell_qty)),
        'details': {
            'symbol': symbol,
            'exchange': 'NSE',
            'brokerage_fees': Decimal('45.00'),
            'statutory_taxes': Decimal('18.50'),
        },
    }


def _mf(
    scheme_code: str,
    units: float,
    buy_nav: float,
    start: date,
    is_sip: bool = False,
    sip_months: int = 0,
    sip_units_each: float = 0.0,
) -> Dict[str, Any]:
    return {
        'category': 'mutual_funds',
        'asset_type': 'mutual_fund',
        'instrument_symbol': scheme_code,
        'display_name': f"MF {scheme_code}",
        'currency': 'INR',
        'valuation_method': 'NAV',
        'start_date': start,
        'initial_units': Decimal(str(units)),
        'buy_nav': Decimal(str(buy_nav)),
        'is_sip': is_sip,
        'sip_months': sip_months,
        'sip_units_each': Decimal(str(sip_units_each)),
        'details': {
            'plan': 'DIRECT',
            'option': 'GROWTH',
            'folio_number': f"FOLIO{abs(hash(f'{scheme_code}-{start}')) % 900000 + 100000}",
        },
    }


def _gold(
    name: str,
    gold_type: str,
    grams: float,
    buy_per_gram: float,
    start: date,
    purity: float = 24.0,
    asset_type: str = 'physical_gold',
    coupon: float | None = None,
) -> Dict[str, Any]:
    return {
        'category': 'gold',
        'asset_type': asset_type,
        'display_name': name,
        'currency': 'INR',
        'valuation_method': 'CONTRACTUAL' if gold_type == 'SGB' else 'MANUAL',
        'start_date': start,
        'weight_grams': Decimal(str(grams)),
        'purity_karat': Decimal(str(purity)),
        'buy_per_gram': Decimal(str(buy_per_gram)),
        'gold_type': gold_type,
        'coupon_rate_pct': Decimal(str(coupon)) if coupon is not None else None,
        'details': {
            'item_name': name,
            'gold_type': gold_type,
            'making_charges': Decimal('2500.00') if gold_type == 'PHYSICAL' else Decimal('0.00'),
            'gst_amount': Decimal('1500.00') if gold_type == 'PHYSICAL' else Decimal('0.00'),
            'sgb_series': 'SGB 2024-25 Series I' if gold_type == 'SGB' else '',
        },
    }


def _real_estate(
    name: str,
    prop_type: str,
    city: str,
    state: str,
    purchase_price: float,
    current_est: float,
    start: date,
    area: float = 1250.0,
    area_unit: str = 'SQ_FT',
    ownership_pct: float = 100.0,
    rental: float = 0.0,
    asset_type: str = 'residential_property',
) -> Dict[str, Any]:
    return {
        'category': 'real_estate',
        'asset_type': asset_type,
        'display_name': name,
        'currency': 'INR',
        'valuation_method': 'APPRAISAL',
        'start_date': start,
        'purchase_price': Decimal(str(purchase_price)),
        'estimated_current_value': Decimal(str(current_est)),
        'ownership_percentage': Decimal(str(ownership_pct)),
        'monthly_rental_income': Decimal(str(rental)),
        'details': {
            'property_name': name,
            'property_type': prop_type,
            'city': city,
            'state': state,
            'area': Decimal(str(area)),
            'area_unit': area_unit,
            'stamp_duty': Decimal(str(round(purchase_price * 0.05, 2))),
            'registration_charges': Decimal('30000.00'),
        },
    }


def _crypto(
    symbol: str,
    qty: float,
    buy_price_inr: float,
    start: date,
    network: str = 'Bitcoin',
    extra_qty: float = 0.0,
) -> Dict[str, Any]:
    return {
        'category': 'crypto',
        'asset_type': 'cryptocurrency',
        'instrument_symbol': symbol,
        'display_name': f"{symbol} Wallet",
        'currency': 'INR',
        'valuation_method': 'MARKET_PRICE',
        'start_date': start,
        'initial_qty': Decimal(str(qty)),
        'buy_price': Decimal(str(buy_price_inr)),
        'extra_qty': Decimal(str(extra_qty)),
        'details': {
            'symbol': symbol,
            'network': network,
            'wallet_type': 'HARDWARE',
            'exchange_name': 'CoinDCX',
            'network_fees': Decimal('250.00'),
        },
    }


# 20 distinct demo users spanning ~₹75K conservative savers up to ~₹1.35Cr HNW multi-asset holders.
DEMO_USER_PROFILES: List[Dict[str, Any]] = [
    {
        'index': 1,
        'email': f'user1@{DEMO_EMAIL_DOMAIN}',
        'password': '@User001',
        'full_name': 'Aarav Sharma',
        'profile_archetype': 'Conservative Young Saver',
        'date_joined': datetime(2025, 9, 10, 9, 30, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Emergency & Starter Savings',
                'description': 'Liquid savings plus starter cumulative FD',
                'base_currency': 'INR',
                'holdings': [
                    _cash('HDFC Savings Reserve', 'HDFC Bank', 'SAVINGS', 42000, date(2025, 10, 1), 3.25),
                    _fd('SBI 1-Year Starter FD', 'State Bank of India', 38000, date(2025, 11, 5), 6.80, 12),
                ],
            }
        ],
    },
    {
        'index': 2,
        'email': f'user2@{DEMO_EMAIL_DOMAIN}',
        'password': '@User002',
        'full_name': 'Diya Patel',
        'profile_archetype': 'Salaried Index & SIP Investor',
        'date_joined': datetime(2025, 4, 15, 11, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Monthly SIP Wealth',
                'description': 'Automated Nifty 50 and Flexi Cap mutual fund accumulation',
                'base_currency': 'INR',
                'holdings': [
                    _cash('ICICI Salary Account', 'ICICI Bank', 'SAVINGS', 85000, date(2025, 5, 1), 3.0),
                    _mf('122639', 1400, 79.5, date(2025, 5, 10), is_sip=True, sip_months=6, sip_units_each=150),
                    _mf('120716', 900, 152.0, date(2025, 6, 15), is_sip=True, sip_months=4, sip_units_each=100),
                ],
            }
        ],
    },
    {
        'index': 3,
        'email': f'user3@{DEMO_EMAIL_DOMAIN}',
        'password': '@User003',
        'full_name': 'Rohan Verma',
        'profile_archetype': 'Growth Equity & Crypto Enthusiast',
        'date_joined': datetime(2024, 11, 20, 8, 15, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Core NSE Growth',
                'description': 'Blue-chip and IT equity picks',
                'base_currency': 'INR',
                'holdings': [
                    _equity('TCS', 95, 2180.0, date(2025, 1, 14), extra_qty=20),
                    _equity('INFY', 180, 995.0, date(2025, 2, 18), sell_qty=30),
                    _equity('BHARTIARTL', 110, 1480.0, date(2025, 4, 2)),
                ],
            },
            {
                'name': 'Digital Assets Satellite',
                'description': 'Long-term self-custodied BTC and ETH',
                'base_currency': 'INR',
                'holdings': [
                    _crypto('BTC', 0.045, 5950000.0, date(2025, 1, 25), 'Bitcoin', extra_qty=0.01),
                    _crypto('ETH', 0.85, 238000.0, date(2025, 3, 12), 'Ethereum'),
                ],
            },
        ],
    },
    {
        'index': 4,
        'email': f'user4@{DEMO_EMAIL_DOMAIN}',
        'password': '@User004',
        'full_name': 'Meera Nair',
        'profile_archetype': 'Debt-Focused Conservative Planner',
        'date_joined': datetime(2024, 8, 5, 10, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Capital Preservation',
                'description': 'Fixed deposits, PPF, and AAA corporate bonds',
                'base_currency': 'INR',
                'holdings': [
                    _cash('Kotak Savings Vault', 'Kotak Mahindra Bank', 'SAVINGS', 175000, date(2024, 9, 1), 3.75, topup=25000),
                    _fd('HDFC Cumulative FD', 'HDFC Bank', 450000, date(2024, 10, 12), 7.40, 36),
                    _fd('SBI PPF Ledger', 'State Bank of India', 260000, date(2024, 9, 15), 7.10, 180, deposit_type='FIXED_DEPOSIT', asset_type='ppf'),
                    _bond('REC 2028 Infrastructure Bond', 'REC Ltd', 'CORPORATE', 1000, 180, 7.90, date(2025, 1, 20), date(2028, 1, 20)),
                ],
            }
        ],
    },
    {
        'index': 5,
        'email': f'user5@{DEMO_EMAIL_DOMAIN}',
        'password': '@User005',
        'full_name': 'Vikram Kulkarni',
        'profile_archetype': 'Balanced Mid-Career Professional',
        'date_joined': datetime(2024, 6, 12, 7, 45, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Family Wealth Core',
                'description': 'Diversified equity, mutual funds, SGB gold, and cash',
                'base_currency': 'INR',
                'holdings': [
                    _cash('Axis Priority Account', 'Axis Bank', 'SAVINGS', 240000, date(2024, 7, 1), 3.5),
                    _equity('RELIANCE', 320, 1185.0, date(2024, 8, 10), extra_qty=60),
                    _equity('HDFCBANK', 380, 725.0, date(2024, 9, 5)),
                    _mf('118834', 4200, 106.0, date(2024, 7, 20)),
                    _gold('RBI SGB Tranche', 'SGB', 35, 6750.0, date(2024, 11, 1), 24.0, 'sovereign_gold_bond', coupon=2.5),
                ],
            },
            {
                'name': 'Fixed Income Ladder',
                'description': 'Staggered FDs for medium-term goals',
                'base_currency': 'INR',
                'holdings': [
                    _fd('ICICI 2-Year FD', 'ICICI Bank', 500000, date(2025, 1, 10), 7.25, 24),
                ],
            },
        ],
    },
    {
        'index': 6,
        'email': f'user6@{DEMO_EMAIL_DOMAIN}',
        'password': '@User006',
        'full_name': 'Ananya Chatterjee',
        'profile_archetype': 'Retiree Income Portfolio',
        'date_joined': datetime(2024, 5, 18, 6, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Retirement Pension & Income',
                'description': 'Senior citizen FDs, sovereign bonds, and dividend blue chips',
                'base_currency': 'INR',
                'holdings': [
                    _cash('SBI Senior Pension A/C', 'State Bank of India', 'SAVINGS', 320000, date(2024, 6, 1), 3.25),
                    _fd('SBI WeCare Senior FD', 'State Bank of India', 1400000, date(2024, 7, 15), 7.80, 60, senior=True),
                    _bond('GOI 2033 Sovereign Bond', 'Government of India', 'GOVERNMENT', 1000, 650, 7.18, date(2024, 8, 22), date(2033, 8, 22), 'SOV', 'sovereign_bond'),
                    _equity('ITC', 900, 415.0, date(2024, 9, 10)),
                ],
            }
        ],
    },
    {
        'index': 7,
        'email': f'user7@{DEMO_EMAIL_DOMAIN}',
        'password': '@User007',
        'full_name': 'Siddharth Joshi',
        'profile_archetype': 'Real Estate & REIT Focused',
        'date_joined': datetime(2024, 4, 2, 12, 20, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Property & Yield',
                'description': 'Urban residential apartment and Embassy/listed REIT stake',
                'base_currency': 'INR',
                'holdings': [
                    _real_estate('Pune Wakad 2BHK Flat', 'RESIDENTIAL', 'Pune', 'Maharashtra', 4600000, 5450000, date(2024, 5, 14), 1080.0, 'SQ_FT', 100.0, 26000.0, 'residential_property'),
                    _real_estate('Dehradun Rajpur Road Plot', 'LAND', 'Dehradun', 'Uttarakhand', 1800000, 2150000, date(2024, 10, 5), 2400.0, 'SQ_FT', 100.0, 0.0, 'land_plot'),
                    _cash('Yes Bank Rental Escrow', 'Yes Bank', 'SAVINGS', 285000, date(2024, 6, 1), 4.0, topup=50000),
                ],
            }
        ],
    },
    {
        'index': 8,
        'email': f'user8@{DEMO_EMAIL_DOMAIN}',
        'password': '@User008',
        'full_name': 'Priya Deshmukh',
        'profile_archetype': 'Gold & Multi-Asset Preserver',
        'date_joined': datetime(2025, 1, 8, 9, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Bullion & Equity Mix',
                'description': 'Physical 22K/24K gold paired with steady MF & equity',
                'base_currency': 'INR',
                'holdings': [
                    _gold('Tanishq 24K Bullion Bars', 'PHYSICAL', 65, 6950.0, date(2025, 2, 10), 24.0, 'physical_gold'),
                    _gold('22K Family Jewellery Reserve', 'PHYSICAL', 90, 6350.0, date(2025, 3, 20), 22.0, 'physical_gold'),
                    _mf('119598', 3500, 77.0, date(2025, 2, 15)),
                    _cash('Bank of Baroda Savings', 'Bank of Baroda', 'SAVINGS', 145000, date(2025, 1, 15), 3.0),
                ],
            }
        ],
    },
    {
        'index': 9,
        'email': f'user9@{DEMO_EMAIL_DOMAIN}',
        'password': '@User009',
        'full_name': 'Karan Malhotra',
        'profile_archetype': 'High Net Worth Multi-Asset',
        'date_joined': datetime(2024, 3, 19, 14, 10, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Core Equity & Funds',
                'description': 'Concentrated Indian large-cap & flexi-cap holdings',
                'base_currency': 'INR',
                'holdings': [
                    _equity('LT', 420, 3120.0, date(2024, 4, 18), extra_qty=80),
                    _equity('ICICIBANK', 950, 1290.0, date(2024, 5, 22)),
                    _equity('RELIANCE', 800, 1190.0, date(2024, 6, 10)),
                    _mf('122639', 16500, 76.4, date(2024, 4, 25)),
                    _mf('120828', 6800, 148.0, date(2024, 7, 11)),
                ],
            },
            {
                'name': 'Real Assets & Yield',
                'description': 'Commercial office unit, bonds, and SGB allocation',
                'base_currency': 'INR',
                'holdings': [
                    _real_estate('Gurugram CyberHub Co-Own Office', 'COMMERCIAL', 'Gurugram', 'Haryana', 4200000, 4850000, date(2024, 8, 1), 620.0, 'SQ_FT', 50.0, 38000.0, 'commercial_property'),
                    _bond('NHAI Tax-Free Series IV', 'NHAI', 'GOVERNMENT', 1000, 850, 7.35, date(2024, 9, 15), date(2031, 9, 15), 'AAA', 'sovereign_bond'),
                    _gold('RBI SGB HNI Holding', 'SGB', 75, 6800.0, date(2024, 10, 1), 24.0, 'sovereign_gold_bond', coupon=2.5),
                    _cash('HDFC Imperia Current', 'HDFC Bank', 'CURRENT', 640000, date(2024, 4, 1), 0.0),
                ],
            },
        ],
    },
    {
        'index': 10,
        'email': f'user10@{DEMO_EMAIL_DOMAIN}',
        'password': '@User010',
        'full_name': 'Sneha Reddy',
        'profile_archetype': 'Tech Career Growth Investor',
        'date_joined': datetime(2025, 2, 24, 11, 30, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Tech & Digital Equity',
                'description': 'IT sector mutual funds, equities, and Solana/ETH',
                'base_currency': 'INR',
                'holdings': [
                    _mf('120503', 14000, 41.2, date(2025, 3, 5), is_sip=True, sip_months=5, sip_units_each=600),
                    _equity('TCS', 140, 2120.0, date(2025, 3, 18)),
                    _equity('INFY', 260, 1040.0, date(2025, 4, 12)),
                    _crypto('SOL', 18.0, 14200.0, date(2025, 4, 20), 'Solana'),
                    _crypto('LINK', 95.0, 1550.0, date(2025, 5, 14), 'Ethereum'),
                    _cash('ICICI Tech Salary Account', 'ICICI Bank', 'SAVINGS', 210000, date(2025, 3, 1), 3.0),
                ],
            }
        ],
    },
    {
        'index': 11,
        'email': f'user11@{DEMO_EMAIL_DOMAIN}',
        'password': '@User011',
        'full_name': 'Arjun Mehta',
        'profile_archetype': 'Small-Cap & Active Equity Builder',
        'date_joined': datetime(2025, 6, 3, 10, 45, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Active Alpha',
                'description': 'High-conviction banking & industrial names plus small-cap MF',
                'base_currency': 'INR',
                'holdings': [
                    _equity('SBIN', 550, 910.0, date(2025, 6, 20), sell_qty=50),
                    _equity('LT', 160, 3290.0, date(2025, 7, 10)),
                    _mf('120828', 3200, 162.5, date(2025, 6, 25)),
                    _cash('IDFC First Savings', 'IDFC First Bank', 'SAVINGS', 195000, date(2025, 6, 15), 5.0),
                ],
            }
        ],
    },
    {
        'index': 12,
        'email': f'user12@{DEMO_EMAIL_DOMAIN}',
        'password': '@User012',
        'full_name': 'Kavya Iyer',
        'profile_archetype': 'Emerging Graduate Starter',
        'date_joined': datetime(2026, 2, 11, 8, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'First Portfolio 2026',
                'description': 'Entry-level cash, index fund, and 1 BTC fraction',
                'base_currency': 'INR',
                'holdings': [
                    _cash('Kotak 811 Savings', 'Kotak Mahindra Bank', 'SAVINGS', 48000, date(2026, 2, 20), 3.5),
                    _mf('120716', 280, 168.0, date(2026, 3, 10)),
                    _crypto('ADA', 320, 74.0, date(2026, 4, 15), 'Cardano'),
                ],
            }
        ],
    },
    {
        'index': 13,
        'email': f'user13@{DEMO_EMAIL_DOMAIN}',
        'password': '@User013',
        'full_name': 'Nikhil Agarwal',
        'profile_archetype': 'NRI Multi-Currency Investor',
        'date_joined': datetime(2024, 9, 14, 16, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'India NRE Equity & FD',
                'description': 'Domestic INR equities and NRE fixed deposit',
                'base_currency': 'INR',
                'holdings': [
                    _fd('HDFC NRE Deposit', 'HDFC Bank', 1200000, date(2024, 10, 1), 7.15, 36),
                    _equity('HDFCBANK', 700, 740.0, date(2024, 11, 10)),
                ],
            },
            {
                'name': 'Global USD Liquidity',
                'description': 'USD cash reserve for international diversification',
                'base_currency': 'USD',
                'holdings': [
                    _cash('US Checking & Money Market', 'Citibank', 'SAVINGS', 14500, date(2025, 1, 5), 4.25, currency='USD'),
                ],
            },
        ],
    },
    {
        'index': 14,
        'email': f'user14@{DEMO_EMAIL_DOMAIN}',
        'password': '@User014',
        'full_name': 'Pooja Banerjee',
        'profile_archetype': 'Steady Dividend & Gold Saver',
        'date_joined': datetime(2025, 3, 21, 9, 20, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Income & Safe Haven',
                'description': 'Dividends, FD ladder, and sovereign gold bonds',
                'base_currency': 'INR',
                'holdings': [
                    _equity('ITC', 1200, 430.0, date(2025, 4, 10)),
                    _fd('Axis 3-Year FD', 'Axis Bank', 620000, date(2025, 4, 1), 7.20, 36),
                    _gold('Digital Gold Vault', 'DIGITAL', 42, 7250.0, date(2025, 5, 18), 24.0, 'digital_gold'),
                    _cash('SBI Savings', 'State Bank of India', 'SAVINGS', 110000, date(2025, 3, 25), 3.0),
                ],
            }
        ],
    },
    {
        'index': 15,
        'email': f'user15@{DEMO_EMAIL_DOMAIN}',
        'password': '@User015',
        'full_name': 'Aditya Rao',
        'profile_archetype': 'All-7-Categories Reference Investor',
        'date_joined': datetime(2024, 10, 1, 7, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Complete Multi-Asset Showcase',
                'description': 'Spans all 7 asset categories in a single portfolio',
                'base_currency': 'INR',
                'holdings': [
                    _cash('HDFC Liquid Savings', 'HDFC Bank', 'SAVINGS', 290000, date(2024, 11, 1), 3.5),
                    _fd('ICICI Corporate FD', 'ICICI Bank', 750000, date(2024, 11, 15), 7.35, 36),
                    _equity('BHARTIARTL', 350, 1510.0, date(2024, 12, 5)),
                    _mf('122639', 6200, 81.0, date(2024, 11, 20)),
                    _gold('24K Gold Coin Reserve', 'PHYSICAL', 40, 7100.0, date(2025, 1, 10), 24.0, 'physical_gold'),
                    _real_estate('Bengaluru Whitefield Studio', 'RESIDENTIAL', 'Bengaluru', 'Karnataka', 2900000, 3350000, date(2024, 12, 1), 650.0, 'SQ_FT', 100.0, 19000.0, 'residential_property'),
                    _crypto('BTC', 0.03, 6200000.0, date(2025, 2, 1), 'Bitcoin'),
                ],
            }
        ],
    },
    {
        'index': 16,
        'email': f'user16@{DEMO_EMAIL_DOMAIN}',
        'password': '@User016',
        'full_name': 'Neha Kapoor',
        'profile_archetype': 'Mutual Fund & Bond Strategist',
        'date_joined': datetime(2025, 5, 9, 13, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Core SIPs & Bonds',
                'description': 'Diversified equity funds cushioned by AAA debentures',
                'base_currency': 'INR',
                'holdings': [
                    _mf('118834', 5200, 112.0, date(2025, 5, 20)),
                    _mf('119598', 4800, 80.5, date(2025, 6, 15)),
                    _bond('L&T Finance NCD', 'L&T Finance', 'CORPORATE', 1000, 400, 8.25, date(2025, 7, 1), date(2029, 7, 1)),
                    _cash('Kotak Savings', 'Kotak Mahindra Bank', 'SAVINGS', 165000, date(2025, 5, 15), 3.5),
                ],
            }
        ],
    },
    {
        'index': 17,
        'email': f'user17@{DEMO_EMAIL_DOMAIN}',
        'password': '@User017',
        'full_name': 'Manish Tiwari',
        'profile_archetype': 'Upper-Tier Entrepreneur Treasury',
        'date_joined': datetime(2024, 7, 22, 10, 30, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Business Surplus Treasury',
                'description': 'Current account cash, bonds, and liquid blue chips',
                'base_currency': 'INR',
                'holdings': [
                    _cash('IndusInd Business Current', 'IndusInd Bank', 'CURRENT', 1150000, date(2024, 8, 1), 0.0),
                    _fd('IndusInd Corporate FD', 'IndusInd Bank', 2200000, date(2024, 9, 1), 7.60, 24),
                    _equity('ICICIBANK', 1200, 1310.0, date(2024, 10, 15)),
                    _equity('SBIN', 1500, 895.0, date(2024, 11, 20)),
                ],
            },
            {
                'name': 'Personal Property & Gold',
                'description': 'Long-horizon family tangible assets',
                'base_currency': 'INR',
                'holdings': [
                    _real_estate('Noida Sector 150 Flat', 'RESIDENTIAL', 'Noida', 'Uttar Pradesh', 3800000, 4450000, date(2024, 8, 18), 1450.0, 'SQ_FT', 100.0, 22000.0, 'residential_property'),
                    _gold('RBI SGB Family Allocation', 'SGB', 50, 6900.0, date(2024, 12, 1), 24.0, 'sovereign_gold_bond', coupon=2.5),
                ],
            },
        ],
    },
    {
        'index': 18,
        'email': f'user18@{DEMO_EMAIL_DOMAIN}',
        'password': '@User018',
        'full_name': 'Shreya Kulkarni',
        'profile_archetype': 'Modest SIP & Gold Builder',
        'date_joined': datetime(2025, 11, 2, 15, 45, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Goal Fund 2026',
                'description': 'Small steady SIPs plus digital gold',
                'base_currency': 'INR',
                'holdings': [
                    _cash('SBI Digital Savings', 'State Bank of India', 'SAVINGS', 72000, date(2025, 11, 10), 3.0),
                    _mf('122639', 1650, 86.0, date(2025, 11, 20), is_sip=True, sip_months=4, sip_units_each=220),
                    _gold('Digital Gold 24K', 'DIGITAL', 18, 7450.0, date(2026, 1, 15), 24.0, 'digital_gold'),
                ],
            }
        ],
    },
    {
        'index': 19,
        'email': f'user19@{DEMO_EMAIL_DOMAIN}',
        'password': '@User019',
        'full_name': 'Rahul Saxena',
        'profile_archetype': 'Crypto & Growth Trader',
        'date_joined': datetime(2025, 8, 17, 18, 10, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'High-Beta Crypto & Equities',
                'description': 'Concentrated digital assets and Indian IT/Telecom',
                'base_currency': 'INR',
                'holdings': [
                    _crypto('BTC', 0.09, 6450000.0, date(2025, 9, 1), 'Bitcoin'),
                    _crypto('ETH', 2.4, 255000.0, date(2025, 9, 15), 'Ethereum', extra_qty=0.6),
                    _crypto('SOL', 35.0, 15400.0, date(2025, 10, 5), 'Solana'),
                    _equity('BHARTIARTL', 450, 1610.0, date(2025, 9, 10)),
                    _cash('HDFC Trading Linked A/C', 'HDFC Bank', 'SAVINGS', 180000, date(2025, 8, 25), 3.25),
                ],
            }
        ],
    },
    {
        'index': 20,
        'email': f'user20@{DEMO_EMAIL_DOMAIN}',
        'password': '@User020',
        'full_name': 'Tanvi Menon',
        'profile_archetype': 'Balanced Family & Education Fund',
        'date_joined': datetime(2025, 1, 29, 9, 0, tzinfo=timezone.utc),
        'portfolios': [
            {
                'name': 'Child Education Corpus',
                'description': 'PPF, index fund, SGB, and bank liquidity',
                'base_currency': 'INR',
                'holdings': [
                    _fd('Post Office PPF', 'India Post / SBI', 480000, date(2025, 2, 1), 7.10, 180, deposit_type='FIXED_DEPOSIT', asset_type='ppf'),
                    _mf('120716', 2800, 155.0, date(2025, 2, 15)),
                    _equity('RELIANCE', 250, 1220.0, date(2025, 3, 20)),
                    _gold('24K Sovereign Gold', 'SGB', 28, 7050.0, date(2025, 4, 10), 24.0, 'sovereign_gold_bond', coupon=2.5),
                    _cash('Federal Bank Family A/C', 'Federal Bank', 'SAVINGS', 215000, date(2025, 2, 5), 3.5),
                ],
            }
        ],
    },
]
