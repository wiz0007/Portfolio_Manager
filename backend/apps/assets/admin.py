"""Django Admin registrations for Investments, Asset Details, Transactions, and Valuations."""
from django.contrib import admin

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin, mask_identifier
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


class ReadOnlyFinancialAdminMixin(DjangoAdminReadAuditMixin):
    """Enforce strictly read-only administrative inspection with field exclusions and read auditing."""

    list_per_page = 25

    def get_readonly_fields(self, request, obj=None):
        excluded = set(getattr(self, 'exclude', ()) or ())
        model_fields = [f.name for f in self.model._meta.fields if f.name not in excluded]
        extra = tuple(f for f in getattr(self, 'readonly_fields', ()) if f not in excluded)
        return tuple(dict.fromkeys([*model_fields, *extra]))

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Investment)
class InvestmentAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    """Read-only Sprint 1 admin for holdings without cross-database SQL JOINs."""

    list_display = (
        'display_name',
        'owner_email',
        'portfolio_name',
        'category',
        'asset_type',
        'currency',
        'initial_value',
        'current_value',
        'is_active',
        'is_visible',
        'created_at',
    )
    search_fields = ('display_name', 'user__email', 'portfolio__name', 'asset_type', 'id')
    list_filter = ('category', 'asset_type', 'currency', 'is_active', 'is_visible', 'valuation_method', 'created_at')
    ordering = ('-created_at',)
    # Explicitly limit select_related to operational DB relations; never join across DB boundaries.
    list_select_related = ('user', 'portfolio')
    readonly_fields = ('instrument_summary',)

    fieldsets = (
        (
            'Holding Identity',
            {
                'fields': (
                    'id',
                    'display_name',
                    'user',
                    'portfolio',
                    'instrument_summary',
                    'category',
                    'asset_type',
                    'is_active',
                    'is_visible',
                    'acquisition_date',
                    'closed_date',
                    'closure_reason',
                )
            },
        ),
        (
            'Valuation & Currency (Read-Only)',
            {'fields': ('currency', 'valuation_method', 'initial_value', 'current_value', 'notes')},
        ),
        (
            'Timestamps',
            {'fields': ('created_at', 'updated_at')},
        ),
    )

    @admin.display(description='Owner', ordering='user__email')
    def owner_email(self, obj: Investment) -> str:
        try:
            return obj.user.email if obj.user else 'Unavailable'
        except Exception:
            return 'Unavailable'

    @admin.display(description='Portfolio', ordering='portfolio__name')
    def portfolio_name(self, obj: Investment) -> str:
        try:
            return obj.portfolio.name if obj.portfolio else 'Unavailable'
        except Exception:
            return 'Unavailable'

    @admin.display(description='Linked Instrument')
    def instrument_summary(self, obj: Investment) -> str:
        if not obj or not obj.instrument_id:
            return 'None'
        try:
            inst = obj.instrument
            return f"{inst.symbol} - {inst.name} ({inst.asset_class})" if inst else f"Unavailable ({obj.instrument_id})"
        except Exception:
            return f"Unavailable ({obj.instrument_id})"


@admin.register(InvestmentTransaction)
class InvestmentTransactionAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    """Strictly immutable, read-only admin for financial transaction ledger entries."""

    list_display = (
        'investment',
        'portfolio',
        'user',
        'transaction_type',
        'transaction_date',
        'amount',
        'currency',
        'reversal_of',
    )
    search_fields = ('investment__display_name', 'portfolio__name', 'user__email', 'notes', 'id')
    list_filter = ('transaction_type', 'currency', 'transaction_date', 'created_at')
    ordering = ('-transaction_date', '-created_at')
    list_select_related = ('investment', 'portfolio', 'user', 'reversal_of')


@admin.register(InvestmentValuation)
class InvestmentValuationAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    """Strictly immutable, read-only admin for historical valuation snapshots."""

    list_display = (
        'investment',
        'valuation_date',
        'amount',
        'currency',
        'valuation_method',
        'source',
        'created_by',
        'created_at',
    )
    search_fields = ('investment__display_name', 'source', 'source_reference', 'notes', 'id')
    list_filter = ('valuation_method', 'currency', 'valuation_date', 'created_at')
    ordering = ('-valuation_date', '-created_at')
    list_select_related = ('investment', 'created_by')


@admin.register(CashAccountDetail)
class CashAccountDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = ('investment', 'bank_name', 'account_type', 'current_balance', 'balance_date', 'interest_rate_pct')
    search_fields = ('bank_name', 'account_nickname', 'investment__display_name')
    list_filter = ('account_type', 'auto_sweep_enabled', 'balance_date')
    ordering = ('-balance_date',)
    list_select_related = ('investment',)


@admin.register(DepositDetail)
class DepositDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = (
        'investment',
        'institution_name',
        'deposit_type',
        'masked_deposit_number',
        'principal_amount',
        'interest_rate_pct',
        'start_date',
        'maturity_date',
    )
    exclude = ('deposit_number',)
    readonly_fields = ('masked_deposit_number',)
    search_fields = ('institution_name', 'deposit_nickname', 'investment__display_name')
    list_filter = ('deposit_type', 'compounding_frequency', 'payout_type', 'is_senior_citizen', 'is_tax_saver')
    ordering = ('-start_date',)
    list_select_related = ('investment',)

    @admin.display(description='Deposit Number (Masked)')
    def masked_deposit_number(self, obj: DepositDetail) -> str:
        return mask_identifier(obj.deposit_number)


@admin.register(BondDetail)
class BondDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = ('bond_name', 'issuer_name', 'bond_type', 'face_value', 'quantity', 'coupon_rate_pct', 'maturity_date')
    search_fields = ('bond_name', 'issuer_name', 'isin', 'investment__display_name')
    list_filter = ('bond_type', 'coupon_frequency', 'purchase_date', 'maturity_date')
    ordering = ('-purchase_date',)
    list_select_related = ('investment',)


@admin.register(EquityDetail)
class EquityDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = ('symbol', 'company_name', 'exchange', 'quantity', 'average_buy_price', 'purchase_date')
    search_fields = ('symbol', 'company_name', 'isin', 'investment__display_name')
    list_filter = ('exchange', 'purchase_date')
    ordering = ('symbol',)
    list_select_related = ('investment',)


@admin.register(MutualFundDetail)
class MutualFundDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = ('scheme_name', 'amc_name', 'plan', 'option', 'masked_folio_number', 'units', 'average_purchase_nav', 'is_sip')
    exclude = ('folio_number',)
    readonly_fields = ('masked_folio_number',)
    search_fields = ('scheme_name', 'amc_name', 'investment__display_name')
    list_filter = ('plan', 'option', 'is_sip', 'purchase_date')
    ordering = ('scheme_name',)
    list_select_related = ('investment',)

    @admin.display(description='Folio Number (Masked)')
    def masked_folio_number(self, obj: MutualFundDetail) -> str:
        return mask_identifier(obj.folio_number)


@admin.register(GoldDetail)
class GoldDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = ('item_name', 'gold_type', 'weight_grams', 'purity_karat', 'purchase_price', 'purchase_date')
    search_fields = ('item_name', 'sgb_series', 'platform_or_provider', 'investment__display_name')
    list_filter = ('gold_type', 'purchase_date')
    ordering = ('-purchase_date',)
    list_select_related = ('investment',)


@admin.register(RealEstateDetail)
class RealEstateDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = (
        'property_name',
        'property_type',
        'city',
        'state',
        'ownership_percentage',
        'purchase_price',
        'estimated_current_value',
    )
    exclude = ('address_line', 'survey_or_plot_number')
    readonly_fields = ('masked_survey_or_plot_number',)
    search_fields = ('property_name', 'city', 'state', 'investment__display_name')
    list_filter = ('property_type', 'state', 'country', 'acquisition_date')
    ordering = ('-acquisition_date',)
    list_select_related = ('investment',)

    @admin.display(description='Survey / Plot Number (Masked)')
    def masked_survey_or_plot_number(self, obj: RealEstateDetail) -> str:
        return mask_identifier(obj.survey_or_plot_number)


@admin.register(CryptoDetail)
class CryptoDetailAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    list_display = ('symbol', 'token_name', 'network', 'quantity', 'purchase_price_per_token', 'purchase_date')
    exclude = ('transaction_hash', 'contract_address')
    readonly_fields = ('masked_transaction_hash', 'masked_contract_address')
    search_fields = ('symbol', 'token_name', 'network', 'exchange_name', 'investment__display_name')
    list_filter = ('network', 'wallet_type', 'purchase_date')
    ordering = ('symbol',)
    list_select_related = ('investment',)

    @admin.display(description='Transaction Hash (Masked)')
    def masked_transaction_hash(self, obj: CryptoDetail) -> str:
        return mask_identifier(obj.transaction_hash)

    @admin.display(description='Contract Address (Masked)')
    def masked_contract_address(self, obj: CryptoDetail) -> str:
        return mask_identifier(obj.contract_address)
