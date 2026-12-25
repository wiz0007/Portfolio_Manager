"""Django Admin registrations for Investments, Asset Details, Transactions, and Valuations."""
from django.contrib import admin

from apps.admin_panel.admin_audit import DjangoAdminReadAuditMixin, mask_identifier
from apps.admin_panel.admin_helpers import (
    ASSET_DETAIL_RELATIONS,
    ReadOnlyFinancialInlineMixin,
    admin_change_link,
    format_money,
    format_quantity,
    resolve_asset_detail_object,
    status_badge,
)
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


class AssetDetailAdminMixin(ReadOnlyFinancialAdminMixin):
    """
    Shared bidirectional owner/portfolio/valuation display & cross-links
    for all 8 asset-specific detail ModelAdmins.
    """

    list_select_related = ('investment', 'investment__user', 'investment__portfolio')
    common_readonly_fields = (
        'owner_link',
        'portfolio_link',
        'holding_link',
        'currency_code',
        'invested_value_display',
        'current_value_display',
        'holding_status_badge',
    )

    def get_readonly_fields(self, request, obj=None):
        base = super().get_readonly_fields(request, obj=obj)
        excluded = set(getattr(self, 'exclude', ()) or ())
        extra = tuple(f for f in self.common_readonly_fields if f not in excluded)
        return tuple(dict.fromkeys([*base, *extra]))

    def get_fieldsets(self, request, obj=None):
        excluded = set(getattr(self, 'exclude', ()) or ())
        excluded.add('investment')
        model_fields = [f.name for f in self.model._meta.fields if f.name not in excluded]
        extra_readonly = [
            f for f in getattr(self, 'readonly_fields', ())
            if f not in excluded and f not in self.common_readonly_fields and f not in model_fields
        ]
        return (
            (
                'Owner, Portfolio & Valuation (Read-Only)',
                {'fields': self.common_readonly_fields},
            ),
            (
                'Asset Holding Details (Read-Only)',
                {'fields': tuple([*model_fields, *extra_readonly])},
            ),
        )

    @admin.display(description='Owner', ordering='investment__user__email')
    def owner_link(self, obj):
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        user = getattr(obj.investment, 'user', None)
        if user is None:
            return '—'
        return admin_change_link(user, label=user.full_name or user.email, subtitle=user.email)

    @admin.display(description='Portfolio', ordering='investment__portfolio__name')
    def portfolio_link(self, obj):
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        portfolio = getattr(obj.investment, 'portfolio', None)
        if portfolio is None:
            return '—'
        return admin_change_link(portfolio, label=portfolio.name, subtitle=portfolio.base_currency)

    @admin.display(description='Holding Record', ordering='investment__display_name')
    def holding_link(self, obj):
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        inv = obj.investment
        return admin_change_link(inv, label=inv.display_name, subtitle=inv.asset_type)

    @admin.display(description='Currency', ordering='investment__currency')
    def currency_code(self, obj) -> str:
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        return (obj.investment.currency or 'INR').upper()

    @admin.display(description='Initial Value', ordering='investment__initial_value')
    def invested_value_display(self, obj) -> str:
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        return format_money(obj.investment.initial_value, obj.investment.currency)

    @admin.display(description='Current Value', ordering='investment__current_value')
    def current_value_display(self, obj) -> str:
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        return format_money(obj.investment.current_value, obj.investment.currency)

    @admin.display(description='Status', ordering='investment__is_active')
    def holding_status_badge(self, obj):
        if obj is None or not getattr(obj, 'investment', None):
            return '—'
        inv = obj.investment
        if not inv.is_active:
            return status_badge('Closed', 'closed')
        if not inv.is_visible:
            return status_badge('Hidden', 'hidden')
        return status_badge('Active', 'active')


class InvestmentTransactionInline(ReadOnlyFinancialInlineMixin, admin.TabularInline):
    model = InvestmentTransaction
    fk_name = 'investment'
    verbose_name = 'Transaction'
    verbose_name_plural = 'Transaction Ledger (Read-Only)'
    fields = ('transaction_date', 'transaction_type', 'amount', 'currency', 'notes')
    readonly_fields = fields
    ordering = ('-transaction_date', '-created_at')


class InvestmentValuationInline(ReadOnlyFinancialInlineMixin, admin.TabularInline):
    model = InvestmentValuation
    fk_name = 'investment'
    verbose_name = 'Valuation Snapshot'
    verbose_name_plural = 'Valuation History (Read-Only)'
    fields = ('valuation_date', 'amount', 'currency', 'valuation_method', 'source')
    readonly_fields = fields
    ordering = ('-valuation_date', '-created_at')


@admin.register(Investment)
class InvestmentAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    """Read-only admin for holdings with owner, portfolio, asset sub-detail, and ledger inlines."""

    list_display = (
        'display_name',
        'owner_link',
        'portfolio_link',
        'category',
        'asset_detail_link',
        'initial_value_formatted',
        'current_value_formatted',
        'holding_status_badge',
        'acquisition_date',
    )
    search_fields = ('display_name', 'user__email', 'user__full_name', 'portfolio__name', 'asset_type', 'id')
    list_filter = ('category', 'asset_type', 'currency', 'is_active', 'is_visible', 'valuation_method', 'created_at')
    ordering = ('-created_at',)
    # Explicitly limit select_related to operational DB relations; never join across DB boundaries.
    list_select_related = ('user', 'portfolio', *ASSET_DETAIL_RELATIONS)
    readonly_fields = (
        'owner_link',
        'portfolio_link',
        'asset_detail_link',
        'instrument_summary',
        'initial_value_formatted',
        'current_value_formatted',
        'holding_status_badge',
    )
    inlines = (InvestmentTransactionInline, InvestmentValuationInline)

    fieldsets = (
        (
            'Holding Identity & Cross-Links (Read-Only)',
            {
                'fields': (
                    'id',
                    'display_name',
                    'owner_link',
                    'portfolio_link',
                    'asset_detail_link',
                    'instrument_summary',
                    'category',
                    'asset_type',
                    'holding_status_badge',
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
            {
                'fields': (
                    'currency',
                    'valuation_method',
                    'initial_value',
                    'current_value',
                    'notes',
                )
            },
        ),
        (
            'Timestamps',
            {'fields': ('created_at', 'updated_at')},
        ),
    )

    @admin.display(description='Owner', ordering='user__email')
    def owner_link(self, obj: Investment):
        try:
            user = obj.user if obj else None
            return admin_change_link(user, label=(user.full_name or user.email), subtitle=user.email) if user else 'Unavailable'
        except Exception:
            return 'Unavailable'

    @admin.display(description='Portfolio', ordering='portfolio__name')
    def portfolio_link(self, obj: Investment):
        try:
            pf = obj.portfolio if obj else None
            return admin_change_link(pf, label=pf.name, subtitle=pf.base_currency) if pf else 'Unavailable'
        except Exception:
            return 'Unavailable'

    @admin.display(description='Asset Details')
    def asset_detail_link(self, obj: Investment):
        detail_obj, label, qty_summary = resolve_asset_detail_object(obj)
        if detail_obj is None:
            return '—'
        return admin_change_link(detail_obj, label=label, subtitle=qty_summary)

    @admin.display(description='Initial Value', ordering='initial_value')
    def initial_value_formatted(self, obj: Investment) -> str:
        return format_money(obj.initial_value, obj.currency) if obj else '—'

    @admin.display(description='Current Value', ordering='current_value')
    def current_value_formatted(self, obj: Investment) -> str:
        return format_money(obj.current_value, obj.currency) if obj else '—'

    @admin.display(description='Status', ordering='is_active')
    def holding_status_badge(self, obj: Investment):
        if obj is None:
            return '—'
        if not obj.is_active:
            return status_badge('Closed', 'closed')
        if not obj.is_visible:
            return status_badge('Hidden', 'hidden')
        return status_badge('Active', 'active')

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
        'investment_link',
        'owner_link',
        'portfolio_link',
        'transaction_type',
        'transaction_date',
        'amount_formatted',
        'reversal_of',
    )
    search_fields = ('investment__display_name', 'portfolio__name', 'user__email', 'user__full_name', 'notes', 'id')
    list_filter = ('transaction_type', 'currency', 'transaction_date', 'created_at')
    ordering = ('-transaction_date', '-created_at')
    list_select_related = ('investment', 'portfolio', 'user', 'reversal_of')

    @admin.display(description='Investment', ordering='investment__display_name')
    def investment_link(self, obj: InvestmentTransaction):
        return admin_change_link(obj.investment, label=obj.investment.display_name) if obj and obj.investment else '—'

    @admin.display(description='Owner', ordering='user__email')
    def owner_link(self, obj: InvestmentTransaction):
        return admin_change_link(obj.user, label=obj.user.full_name or obj.user.email, subtitle=obj.user.email) if obj and obj.user else '—'

    @admin.display(description='Portfolio', ordering='portfolio__name')
    def portfolio_link(self, obj: InvestmentTransaction):
        return admin_change_link(obj.portfolio, label=obj.portfolio.name) if obj and obj.portfolio else '—'

    @admin.display(description='Amount', ordering='amount')
    def amount_formatted(self, obj: InvestmentTransaction) -> str:
        return format_money(obj.amount, obj.currency) if obj else '—'


@admin.register(InvestmentValuation)
class InvestmentValuationAdmin(ReadOnlyFinancialAdminMixin, admin.ModelAdmin):
    """Strictly immutable, read-only admin for historical valuation snapshots."""

    list_display = (
        'investment_link',
        'owner_link',
        'valuation_date',
        'amount_formatted',
        'valuation_method',
        'source',
        'created_at',
    )
    search_fields = ('investment__display_name', 'investment__user__email', 'source', 'source_reference', 'notes', 'id')
    list_filter = ('valuation_method', 'currency', 'valuation_date', 'created_at')
    ordering = ('-valuation_date', '-created_at')
    list_select_related = ('investment', 'investment__user', 'created_by')

    @admin.display(description='Investment', ordering='investment__display_name')
    def investment_link(self, obj: InvestmentValuation):
        return admin_change_link(obj.investment, label=obj.investment.display_name) if obj and obj.investment else '—'

    @admin.display(description='Owner', ordering='investment__user__email')
    def owner_link(self, obj: InvestmentValuation):
        user = getattr(obj.investment, 'user', None) if obj and obj.investment else None
        return admin_change_link(user, label=user.full_name or user.email, subtitle=user.email) if user else '—'

    @admin.display(description='Amount', ordering='amount')
    def amount_formatted(self, obj: InvestmentValuation) -> str:
        return format_money(obj.amount, obj.currency) if obj else '—'


@admin.register(CashAccountDetail)
class CashAccountDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'bank_name',
        'account_type',
        'balance_formatted',
        'owner_link',
        'portfolio_link',
        'holding_status_badge',
        'balance_date',
        'interest_rate_pct',
    )
    search_fields = (
        'bank_name',
        'account_nickname',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('account_type', 'auto_sweep_enabled', 'investment__is_active', 'investment__currency', 'balance_date')
    ordering = ('-balance_date',)

    @admin.display(description='Balance', ordering='current_balance')
    def balance_formatted(self, obj: CashAccountDetail) -> str:
        curr = obj.investment.currency if obj and obj.investment else ''
        return format_money(obj.current_balance, curr) if obj else '—'


@admin.register(DepositDetail)
class DepositDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'institution_name',
        'deposit_type',
        'masked_deposit_number',
        'principal_formatted',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'interest_rate_pct',
        'maturity_date',
    )
    exclude = ('deposit_number',)
    readonly_fields = ('masked_deposit_number',)
    search_fields = (
        'institution_name',
        'deposit_nickname',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = (
        'deposit_type',
        'compounding_frequency',
        'payout_type',
        'is_senior_citizen',
        'is_tax_saver',
        'investment__is_active',
        'investment__currency',
    )
    ordering = ('-start_date',)

    @admin.display(description='Deposit Number (Masked)')
    def masked_deposit_number(self, obj: DepositDetail) -> str:
        return mask_identifier(obj.deposit_number) if obj else '—'

    @admin.display(description='Principal', ordering='principal_amount')
    def principal_formatted(self, obj: DepositDetail) -> str:
        curr = obj.investment.currency if obj and obj.investment else ''
        return format_money(obj.principal_amount, curr) if obj else '—'


@admin.register(BondDetail)
class BondDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'bond_name',
        'issuer_name',
        'bond_type',
        'formatted_quantity',
        'invested_value_display',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'coupon_rate_pct',
        'maturity_date',
    )
    search_fields = (
        'bond_name',
        'issuer_name',
        'isin',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('bond_type', 'coupon_frequency', 'investment__is_active', 'investment__currency', 'purchase_date', 'maturity_date')
    ordering = ('-purchase_date',)

    @admin.display(description='Quantity', ordering='quantity')
    def formatted_quantity(self, obj: BondDetail) -> str:
        return format_quantity(obj.quantity) if obj else '—'


@admin.register(EquityDetail)
class EquityDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'symbol',
        'company_name',
        'exchange',
        'formatted_quantity',
        'avg_buy_price_formatted',
        'invested_value_display',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'holding_status_badge',
        'purchase_date',
    )
    search_fields = (
        'symbol',
        'company_name',
        'isin',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('exchange', 'investment__is_active', 'investment__currency', 'purchase_date')
    ordering = ('symbol',)

    @admin.display(description='Quantity', ordering='quantity')
    def formatted_quantity(self, obj: EquityDetail) -> str:
        return format_quantity(obj.quantity) if obj else '—'

    @admin.display(description='Avg Buy Price', ordering='average_buy_price')
    def avg_buy_price_formatted(self, obj: EquityDetail) -> str:
        curr = obj.investment.currency if obj and obj.investment else ''
        return format_money(obj.average_buy_price, curr) if obj else '—'


@admin.register(MutualFundDetail)
class MutualFundDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'scheme_name',
        'amc_name',
        'plan',
        'option',
        'masked_folio_number',
        'formatted_units',
        'invested_value_display',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'is_sip',
    )
    exclude = ('folio_number',)
    readonly_fields = ('masked_folio_number',)
    search_fields = (
        'scheme_name',
        'amc_name',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('plan', 'option', 'is_sip', 'investment__is_active', 'investment__currency', 'purchase_date')
    ordering = ('scheme_name',)

    @admin.display(description='Folio Number (Masked)')
    def masked_folio_number(self, obj: MutualFundDetail) -> str:
        return mask_identifier(obj.folio_number) if obj else '—'

    @admin.display(description='Units', ordering='units')
    def formatted_units(self, obj: MutualFundDetail) -> str:
        return format_quantity(obj.units) if obj else '—'


@admin.register(GoldDetail)
class GoldDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'item_name',
        'gold_type',
        'formatted_weight',
        'purity_karat',
        'invested_value_display',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'purchase_date',
    )
    search_fields = (
        'item_name',
        'sgb_series',
        'platform_or_provider',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('gold_type', 'investment__is_active', 'investment__currency', 'purchase_date')
    ordering = ('-purchase_date',)

    @admin.display(description='Weight (g)', ordering='weight_grams')
    def formatted_weight(self, obj: GoldDetail) -> str:
        return format_quantity(obj.weight_grams, 'g') if obj and obj.weight_grams is not None else '—'


@admin.register(RealEstateDetail)
class RealEstateDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'property_name',
        'property_type',
        'city',
        'state',
        'invested_value_display',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'holding_status_badge',
    )
    exclude = ('address_line', 'survey_or_plot_number')
    readonly_fields = ('masked_survey_or_plot_number',)
    search_fields = (
        'property_name',
        'city',
        'state',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('property_type', 'state', 'country', 'investment__is_active', 'investment__currency', 'acquisition_date')
    ordering = ('-acquisition_date',)

    @admin.display(description='Survey / Plot Number (Masked)')
    def masked_survey_or_plot_number(self, obj: RealEstateDetail) -> str:
        return mask_identifier(obj.survey_or_plot_number) if obj else '—'


@admin.register(CryptoDetail)
class CryptoDetailAdmin(AssetDetailAdminMixin, admin.ModelAdmin):
    list_display = (
        'symbol',
        'token_name',
        'network',
        'formatted_quantity',
        'unit_price_display',
        'invested_value_display',
        'current_value_display',
        'owner_link',
        'portfolio_link',
        'holding_status_badge',
        'purchase_date',
    )
    exclude = ('transaction_hash', 'contract_address')
    readonly_fields = ('masked_transaction_hash', 'masked_contract_address')
    search_fields = (
        'symbol',
        'token_name',
        'network',
        'exchange_name',
        'investment__display_name',
        'investment__user__email',
        'investment__user__full_name',
        'investment__portfolio__name',
    )
    list_filter = ('network', 'wallet_type', 'investment__is_active', 'investment__currency', 'purchase_date')
    ordering = ('symbol',)

    @admin.display(description='Quantity', ordering='quantity')
    def formatted_quantity(self, obj: CryptoDetail) -> str:
        return format_quantity(obj.quantity, obj.symbol) if obj else '—'

    @admin.display(description='Buy Price / Token', ordering='purchase_price_per_token')
    def unit_price_display(self, obj: CryptoDetail) -> str:
        curr = obj.investment.currency if obj and obj.investment else ''
        return format_money(obj.purchase_price_per_token, curr) if obj else '—'

    @admin.display(description='Transaction Hash (Masked)')
    def masked_transaction_hash(self, obj: CryptoDetail) -> str:
        return mask_identifier(obj.transaction_hash) if obj else '—'

    @admin.display(description='Contract Address (Masked)')
    def masked_contract_address(self, obj: CryptoDetail) -> str:
        return mask_identifier(obj.contract_address) if obj else '—'
