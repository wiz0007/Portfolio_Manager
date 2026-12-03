from rest_framework import serializers

from apps.assets.models import (
    BondDetail,
    CashAccountDetail,
    CryptoDetail,
    DepositDetail,
    EquityDetail,
    GoldDetail,
    InvestmentTransaction,
    InvestmentValuation,
    MutualFundDetail,
    RealEstateDetail,
)


class CashAccountDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashAccountDetail
        fields = [
            'bank_name',
            'account_nickname',
            'account_type',
            'current_balance',
            'balance_date',
            'interest_rate_pct',
            'interest_credit_frequency',
            'auto_sweep_enabled',
            'sweep_out_threshold',
            'sweep_retained_balance',
            'sweep_increment',
            'overdraft_limit',
        ]


class DepositDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = DepositDetail
        fields = [
            'institution_name',
            'deposit_nickname',
            'deposit_type',
            'principal_amount',
            'monthly_installment',
            'start_date',
            'tenure_value',
            'tenure_unit',
            'interest_rate_pct',
            'compounding_frequency',
            'payout_type',
            'maturity_date',
            'maturity_amount',
            'is_senior_citizen',
            'is_tax_saver',
            'auto_renewal',
        ]


class BondDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = BondDetail
        fields = [
            'bond_name',
            'issuer_name',
            'bond_type',
            'isin',
            'face_value',
            'purchase_price',
            'quantity',
            'coupon_rate_pct',
            'coupon_frequency',
            'purchase_date',
            'maturity_date',
            'credit_rating',
        ]


class EquityDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = EquityDetail
        fields = [
            'company_name',
            'symbol',
            'exchange',
            'isin',
            'quantity',
            'average_buy_price',
            'purchase_date',
            'brokerage_fees',
            'statutory_taxes',
        ]


class MutualFundDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = MutualFundDetail
        fields = [
            'amc_name',
            'scheme_name',
            'scheme_category',
            'plan',
            'option',
            'units',
            'average_purchase_nav',
            'purchase_date',
            'is_sip',
            'sip_amount',
            'sip_frequency',
        ]


class GoldDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoldDetail
        fields = [
            'item_name',
            'gold_type',
            'weight_grams',
            'purity_karat',
            'purchase_price',
            'purchase_date',
            'making_charges',
            'gst_amount',
            'platform_or_provider',
            'sgb_series',
            'coupon_rate_pct',
            'maturity_date',
        ]


class RealEstateDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = RealEstateDetail
        fields = [
            'property_name',
            'property_type',
            'land_classification',
            'property_use',
            'country',
            'state',
            'city',
            'district',
            'tehsil',
            'locality',
            'village',
            'survey_or_plot_number',
            'address_line',
            'area',
            'area_unit',
            'ownership_percentage',
            'purchase_price',
            'acquisition_date',
            'stamp_duty',
            'registration_charges',
            'other_acquisition_costs',
            'renovation_expenses',
            'monthly_rental_income',
            'estimated_current_value',
            'valuation_date',
            'valuation_source',
            'expected_annual_appreciation',
        ]


class CryptoDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = CryptoDetail
        fields = [
            'token_name',
            'symbol',
            'network',
            'contract_address',
            'quantity',
            'purchase_price_per_token',
            'purchase_date',
            'wallet_type',
            'exchange_name',
            'network_fees',
        ]


class InvestmentTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestmentTransaction
        fields = [
            'id',
            'transaction_type',
            'transaction_date',
            'units',
            'price_per_unit',
            'amount',
            'gross_amount',
            'fees',
            'taxes',
            'net_cash_flow',
            'currency',
            'notes',
            'reversal_of',
            'reversal_reason',
            'created_at',
        ]


class InvestmentValuationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestmentValuation
        fields = [
            'id',
            'valuation_date',
            'amount',
            'currency',
            'valuation_method',
            'source',
            'source_reference',
            'observed_at',
            'notes',
            'metadata',
            'created_at',
        ]
