"""Centralized acquisition-date resolution and masked asset-detail projection for admin views."""
import logging
from datetime import date
from typing import Any, Dict, Optional, Tuple

from django.core.exceptions import ObjectDoesNotExist

from apps.admin_panel.masking import mask_identifier
from apps.assets.models.investment import Investment

logger = logging.getLogger(__name__)


def _get_optional_detail(inv: Investment, attr_name: str):
    """Fetch reverse OneToOne asset detail safely, surfacing unexpected DB errors."""
    try:
        return getattr(inv, attr_name)
    except (ObjectDoesNotExist, AttributeError):
        return None


def extract_investment_details_and_date(inv: Investment) -> Tuple[Optional[date], Dict[str, Any]]:
    """
    Resolve acquisition/opening date and masked asset-specific detail fields.

    Precedence for acquisition date:
    1. Universal `Investment.acquisition_date` (when present)
    2. Authoritative asset-specific detail date (never fabricated from created_at,
       CashAccountDetail.balance_date, or today)
    3. None when no reliable source exists
    """
    universal_date = getattr(inv, 'acquisition_date', None)
    cat = inv.category
    asset_date: Optional[date] = None
    details: Dict[str, Any] = {}

    try:
        if cat == 'cash':
            d = _get_optional_detail(inv, 'cash_detail')
            if d is not None:
                # Cash balance_date is a balance snapshot date, never an acquisition date.
                details = {
                    'bank_name': d.bank_name,
                    'account_type': d.account_type,
                    'account_nickname': d.account_nickname,
                    'masked_account_number': d.masked_account_number,
                    'current_balance': str(d.current_balance),
                    'balance_date': d.balance_date,
                    'interest_rate_pct': str(d.interest_rate_pct),
                    'auto_sweep_enabled': d.auto_sweep_enabled,
                }
        elif cat == 'fixed_income':
            bond_d = _get_optional_detail(inv, 'bond_detail')
            deposit_d = _get_optional_detail(inv, 'deposit_detail') if bond_d is None else None
            if bond_d is not None:
                d = bond_d
                asset_date = d.purchase_date
                details = {
                    'bond_name': d.bond_name,
                    'issuer_name': d.issuer_name,
                    'bond_type': d.bond_type,
                    'isin': d.isin,
                    'face_value': str(d.face_value),
                    'purchase_price': str(d.purchase_price),
                    'quantity': str(d.quantity),
                    'coupon_rate_pct': str(d.coupon_rate_pct),
                    'coupon_frequency': d.coupon_frequency,
                    'purchase_date': d.purchase_date,
                    'maturity_date': d.maturity_date,
                    'credit_rating': d.credit_rating,
                }
            elif deposit_d is not None:
                d = deposit_d
                asset_date = d.start_date
                details = {
                    'institution_name': d.institution_name,
                    'deposit_nickname': d.deposit_nickname,
                    'deposit_type': d.deposit_type,
                    'masked_deposit_number': mask_identifier(d.deposit_number),
                    'principal_amount': str(d.principal_amount),
                    'interest_rate_pct': str(d.interest_rate_pct),
                    'compounding_frequency': d.compounding_frequency,
                    'payout_type': d.payout_type,
                    'start_date': d.start_date,
                    'maturity_date': d.maturity_date,
                    'is_senior_citizen': d.is_senior_citizen,
                    'is_tax_saver': d.is_tax_saver,
                }
        elif cat == 'equity':
            d = _get_optional_detail(inv, 'equity_detail')
            if d is not None:
                asset_date = d.purchase_date
                details = {
                    'symbol': d.symbol,
                    'company_name': d.company_name,
                    'exchange': d.exchange,
                    'isin': d.isin,
                    'quantity': str(d.quantity),
                    'average_buy_price': str(d.average_buy_price),
                    'purchase_date': d.purchase_date,
                }
        elif cat == 'mutual_funds':
            d = _get_optional_detail(inv, 'mutual_fund_detail')
            if d is not None:
                asset_date = d.purchase_date
                details = {
                    'scheme_name': d.scheme_name,
                    'amc_name': d.amc_name,
                    'scheme_category': d.scheme_category,
                    'plan': d.plan,
                    'option': d.option,
                    'masked_folio_number': mask_identifier(d.folio_number),
                    'units': str(d.units),
                    'average_purchase_nav': str(d.average_purchase_nav),
                    'purchase_date': d.purchase_date,
                    'is_sip': d.is_sip,
                    'sip_frequency': d.sip_frequency,
                }
        elif cat == 'gold':
            d = _get_optional_detail(inv, 'gold_detail')
            if d is not None:
                asset_date = d.purchase_date
                details = {
                    'item_name': d.item_name,
                    'gold_type': d.gold_type,
                    'weight_grams': str(d.weight_grams) if d.weight_grams is not None else None,
                    'purity_karat': str(d.purity_karat) if d.purity_karat is not None else None,
                    'purchase_price': str(d.purchase_price),
                    'purchase_date': d.purchase_date,
                    'platform_or_provider': d.platform_or_provider,
                    'sgb_series': d.sgb_series,
                    'maturity_date': d.maturity_date,
                }
        elif cat == 'real_estate':
            d = _get_optional_detail(inv, 'real_estate_detail')
            if d is not None:
                asset_date = d.acquisition_date
                details = {
                    'property_name': d.property_name,
                    'property_type': d.property_type,
                    'city': d.city,
                    'state': d.state,
                    'country': d.country,
                    'masked_survey_or_plot_number': mask_identifier(d.survey_or_plot_number),
                    'area': str(d.area) if d.area is not None else None,
                    'area_unit': d.area_unit,
                    'ownership_percentage': str(d.ownership_percentage),
                    'purchase_price': str(d.purchase_price),
                    'estimated_current_value': (
                        str(d.estimated_current_value) if d.estimated_current_value is not None else None
                    ),
                    'acquisition_date': d.acquisition_date,
                    'valuation_date': d.valuation_date,
                }
        elif cat == 'crypto':
            d = _get_optional_detail(inv, 'crypto_detail')
            if d is not None:
                asset_date = d.purchase_date
                details = {
                    'symbol': d.symbol,
                    'token_name': d.token_name,
                    'network': d.network,
                    'wallet_type': d.wallet_type,
                    'exchange_name': d.exchange_name,
                    'masked_contract_address': mask_identifier(d.contract_address),
                    'masked_transaction_hash': mask_identifier(d.transaction_hash),
                    'quantity': str(d.quantity),
                    'purchase_price_per_token': str(d.purchase_price_per_token),
                    'purchase_date': d.purchase_date,
                }
    except Exception:
        logger.exception("Unexpected error extracting asset details for investment_id=%s", getattr(inv, 'id', None))
        raise

    return (universal_date or asset_date), details


def resolve_acquisition_date(inv: Investment) -> Optional[date]:
    """Return authoritative acquisition/opening date or None without fabricating missing dates."""
    acq_date, _ = extract_investment_details_and_date(inv)
    return acq_date
