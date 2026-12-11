"""Serializers for Sprint 1 & Sprint 2 Admin Panel APIs."""
from rest_framework import serializers

from apps.admin_panel.models import MAX_AUDIT_REASON_LENGTH, AdminAuditLog
from apps.admin_panel.services.asset_detail_mapper import resolve_acquisition_date
from apps.admin_panel.services.user_management_service import (
    AdminUserManagementService,
    compute_account_duration_label,
)
from apps.assets.models.investment import Investment
from apps.users.models import User


class AdminMeSerializer(serializers.ModelSerializer):
    """Minimal authenticated administrator profile and role summary."""

    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'full_name',
            'email',
            'is_staff',
            'is_superuser',
            'is_active',
            'is_email_verified',
            'permissions',
        )
        read_only_fields = fields

    def get_permissions(self, obj: User) -> dict:
        return {
            'can_access_admin_panel': bool(obj.is_active and obj.is_staff),
            'can_manage_groups_and_permissions': bool(obj.is_active and obj.is_superuser),
            'is_superuser': bool(obj.is_superuser),
        }


class AdminUserListItemSerializer(serializers.Serializer):
    """Lightweight user listing projection with pre-aggregated financial summaries."""

    def to_representation(self, instance: User) -> dict:
        summaries = self.context.get('financial_summaries', {})
        fin = summaries.get(instance.id, {})
        return {
            'id': str(instance.id),
            'full_name': instance.full_name,
            'email': instance.email,
            'date_joined': instance.date_joined.isoformat() if instance.date_joined else None,
            'account_duration': compute_account_duration_label(instance.date_joined),
            'last_login': instance.last_login.isoformat() if instance.last_login else None,
            'last_activity_at': instance.last_activity_at.isoformat() if instance.last_activity_at else None,
            'is_active': instance.is_active,
            'is_staff': instance.is_staff,
            'is_superuser': instance.is_superuser,
            'is_demo': instance.is_demo,
            'email_verified_at': instance.email_verified_at.isoformat() if instance.email_verified_at else None,
            'is_email_verified': instance.is_email_verified,
            'portfolio_count': fin.get('portfolio_count', 0),
            'investment_count': fin.get('investment_count', 0),
            'active_investment_count': fin.get('active_investment_count', 0),
            'closed_investment_count': fin.get('closed_investment_count', 0),
            'current_portfolio_value': str(fin.get('current_portfolio_value', '0.00')),
            'active_current_valuation': str(fin.get('active_current_valuation', fin.get('current_portfolio_value', '0.00'))),
            'closed_last_recorded_valuation': str(fin.get('closed_last_recorded_valuation', '0.00')),
            'base_currency': fin.get('base_currency', 'INR'),
            'as_of_date': fin.get('as_of_date'),
            'valuation_status': fin.get('valuation_status', 'NO_HOLDINGS'),
            'is_complete': fin.get('is_complete', True),
            'verified_holdings_count': fin.get('verified_holdings_count', 0),
            'unverified_valuation_count': fin.get('unverified_valuation_count', 0),
            'missing_fx_count': fin.get('missing_fx_count', 0),
            'unconverted_holdings_count': fin.get('unconverted_holdings_count', 0),
            'missing_valuation_count': fin.get('missing_valuation_count', 0),
            'stale_fx_holdings_count': fin.get('stale_fx_holdings_count', 0),
            'included_holding_count': fin.get('included_holding_count', 0),
            'excluded_holding_count': fin.get('excluded_holding_count', 0),
        }


class AdminUserInvestmentSerializer(serializers.Serializer):
    """Read-only investment inspection serializer preserving asset-specific detail schemas."""

    def to_representation(self, inv: Investment) -> dict:
        acq_date, details = AdminUserManagementService.extract_investment_details(inv)
        serialized_details = {
            k: (v.isoformat() if hasattr(v, 'isoformat') else v)
            for k, v in details.items()
        }
        return {
            'id': str(inv.id),
            'display_name': inv.display_name,
            'category': inv.category,
            'asset_type': inv.asset_type,
            'portfolio_id': str(inv.portfolio_id),
            'portfolio_name': inv.portfolio.name if inv.portfolio else None,
            'currency': inv.currency,
            'valuation_method': inv.valuation_method,
            'initial_value': str(inv.initial_value) if inv.initial_value is not None else None,
            'current_value': str(inv.current_value) if inv.current_value is not None else None,
            'is_active': inv.is_active,
            'is_visible': inv.is_visible,
            'closed_date': inv.closed_date.isoformat() if inv.closed_date else None,
            'closure_reason': inv.closure_reason,
            'created_at': inv.created_at.isoformat() if inv.created_at else None,
            'acquisition_date': acq_date.isoformat() if acq_date else None,
            'asset_details': serialized_details,
        }


class AdminInvestmentListItemSerializer(serializers.Serializer):
    """Central administrative investment list/portfolio-investments projection."""

    def to_representation(self, inv: Investment) -> dict:
        acq_date = resolve_acquisition_date(inv)
        owner = getattr(inv, 'user', None)
        portfolio = getattr(inv, 'portfolio', None)
        return {
            'id': str(inv.id),
            'display_name': inv.display_name,
            'category': inv.category,
            'asset_type': inv.asset_type,
            'currency': inv.currency,
            'valuation_method': inv.valuation_method,
            'initial_value': str(inv.initial_value) if inv.initial_value is not None else None,
            'current_value': str(inv.current_value) if inv.current_value is not None else None,
            'is_active': inv.is_active,
            'is_visible': inv.is_visible,
            'acquisition_date': acq_date.isoformat() if acq_date else None,
            'closed_date': inv.closed_date.isoformat() if inv.closed_date else None,
            'closure_reason': inv.closure_reason,
            'created_at': inv.created_at.isoformat() if inv.created_at else None,
            'updated_at': inv.updated_at.isoformat() if inv.updated_at else None,
            'customer': {
                'id': str(owner.id) if owner else None,
                'full_name': owner.full_name if owner else '',
                'email': owner.email if owner else '',
            },
            'portfolio': {
                'id': str(portfolio.id) if portfolio else None,
                'name': portfolio.name if portfolio else '',
                'base_currency': portfolio.base_currency if portfolio else 'INR',
                'is_archived': portfolio.is_archived if portfolio else False,
            },
        }


class AdminReasonActionSerializer(serializers.Serializer):
    """Validates non-empty bounded reason and rejects unexpected extra payload fields."""

    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=MAX_AUDIT_REASON_LENGTH,
        trim_whitespace=True,
        error_messages={
            'required': 'A reason is required for this administrative action.',
            'blank': 'Reason cannot be blank.',
            'max_length': f'Reason cannot exceed {MAX_AUDIT_REASON_LENGTH} characters.',
        },
    )

    ALLOWED_FIELDS = {'reason'}

    def validate(self, attrs):
        unexpected = set(self.initial_data.keys()) - self.ALLOWED_FIELDS
        if unexpected:
            raise serializers.ValidationError({
                field: 'This field cannot be modified through this endpoint.'
                for field in sorted(unexpected)
            })
        return attrs


class AdminInvestmentCloseSerializer(serializers.Serializer):
    """Validates closure date and mandatory closure reason while rejecting financial field edits."""

    closed_date = serializers.DateField(required=True)
    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=MAX_AUDIT_REASON_LENGTH,
        trim_whitespace=True,
        error_messages={
            'required': 'A closure reason is required.',
            'blank': 'Closure reason cannot be blank.',
            'max_length': f'Closure reason cannot exceed {MAX_AUDIT_REASON_LENGTH} characters.',
        },
    )

    ALLOWED_FIELDS = {'closed_date', 'reason'}

    def validate(self, attrs):
        unexpected = set(self.initial_data.keys()) - self.ALLOWED_FIELDS
        if unexpected:
            raise serializers.ValidationError({
                field: 'This field cannot be modified through the closure endpoint.'
                for field in sorted(unexpected)
            })
        return attrs


class AdminUserAuditActivitySerializer(serializers.ModelSerializer):
    """Serializes administrative status-change audit events for a user."""

    actor_email = serializers.SerializerMethodField()

    class Meta:
        model = AdminAuditLog
        fields = ('id', 'actor_email', 'actor_type', 'action', 'changes', 'reason', 'created_at')
        read_only_fields = fields

    def get_actor_email(self, obj: AdminAuditLog):
        return obj.actor.email if obj.actor_id and obj.actor else None


class AdminUserStatusUpdateSerializer(serializers.Serializer):
    """Strict serializer allowing only controlled account activation/deactivation."""

    is_active = serializers.BooleanField(required=True)
    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=500,
        trim_whitespace=True,
        error_messages={
            'required': 'A reason is required for administrative account status changes.',
            'blank': 'Reason cannot be blank.',
            'max_length': 'Reason cannot exceed 500 characters.',
        },
    )

    ALLOWED_FIELDS = {'is_active', 'reason'}

    def validate(self, attrs):
        unexpected = set(self.initial_data.keys()) - self.ALLOWED_FIELDS
        if unexpected:
            raise serializers.ValidationError({
                field: 'This field cannot be modified through the user status endpoint.'
                for field in sorted(unexpected)
            })
        return attrs


class _CompletenessMetadataSerializer(serializers.Serializer):
    total_holdings_count = serializers.IntegerField()
    verified_holdings_count = serializers.IntegerField()
    unverified_valuation_count = serializers.IntegerField()
    missing_valuation_count = serializers.IntegerField()
    missing_fx_count = serializers.IntegerField()
    unconverted_holdings_count = serializers.IntegerField()
    stale_fx_holdings_count = serializers.IntegerField()
    included_holding_count = serializers.IntegerField()
    excluded_holding_count = serializers.IntegerField()
    missing_fx_currencies = serializers.ListField(child=serializers.CharField())
    stale_fx_currencies = serializers.ListField(child=serializers.CharField())
    fx_freshness_status = serializers.CharField()
    reporting_currency = serializers.CharField()
    as_of_date = serializers.CharField()
    valuation_status = serializers.CharField()
    is_complete = serializers.BooleanField()
    calculated_amount = serializers.CharField()


class AdminDashboardOverviewSerializer(serializers.Serializer):
    """Explicit response contract for GET /api/v1/admin/dashboard/overview/."""

    demo_mode = serializers.CharField()
    includes_demo_data = serializers.BooleanField()
    as_of_date = serializers.CharField()
    reporting_currency = serializers.CharField()
    total_users = serializers.IntegerField()
    genuine_users = serializers.IntegerField()
    demo_users = serializers.IntegerField()
    portfolio_count = serializers.IntegerField()
    active_portfolio_count = serializers.IntegerField()
    archived_portfolio_count = serializers.IntegerField()
    active_investment_count = serializers.IntegerField()
    closed_investment_count = serializers.IntegerField()
    hidden_investment_count = serializers.IntegerField()
    total_aum = serializers.DecimalField(max_digits=20, decimal_places=2)
    closed_aum = serializers.DecimalField(max_digits=20, decimal_places=2)
    closed_last_recorded_valuation = serializers.DecimalField(max_digits=20, decimal_places=2)
    valuation_status = serializers.CharField()
    is_complete = serializers.BooleanField()
    total_holdings_count = serializers.IntegerField()
    verified_holdings_count = serializers.IntegerField()
    unverified_valuation_count = serializers.IntegerField()
    missing_valuation_count = serializers.IntegerField()
    missing_fx_count = serializers.IntegerField()
    unconverted_holdings_count = serializers.IntegerField()
    included_holding_count = serializers.IntegerField()
    excluded_holding_count = serializers.IntegerField()
    missing_fx_currencies = serializers.ListField(child=serializers.CharField())
    stale_fx_holdings_count = serializers.IntegerField()
    stale_fx_currencies = serializers.ListField(child=serializers.CharField())
    active_valuation_completeness = _CompletenessMetadataSerializer()
    closed_valuation_completeness = _CompletenessMetadataSerializer()
    tier_distribution = serializers.DictField(child=serializers.IntegerField())
    portfolio_size_distribution = serializers.DictField(child=serializers.IntegerField())


class _AllocationCategorySerializer(serializers.Serializer):
    key = serializers.CharField()
    name = serializers.CharField()
    market_value = serializers.DecimalField(max_digits=20, decimal_places=2)
    percentage = serializers.DecimalField(max_digits=6, decimal_places=2)
    holding_count = serializers.IntegerField()
    user_count = serializers.IntegerField()


class AdminDashboardAllocationSerializer(serializers.Serializer):
    """Explicit response contract for GET /api/v1/admin/dashboard/allocation/."""

    demo_mode = serializers.CharField()
    includes_demo_data = serializers.BooleanField()
    as_of_date = serializers.CharField()
    reporting_currency = serializers.CharField()
    denominator_scope = serializers.CharField()
    is_complete = serializers.BooleanField()
    valuation_status = serializers.CharField()
    total_aum = serializers.DecimalField(max_digits=20, decimal_places=2)
    total_holdings_count = serializers.IntegerField()
    verified_holdings_count = serializers.IntegerField()
    unverified_valuation_count = serializers.IntegerField()
    missing_valuation_count = serializers.IntegerField()
    missing_fx_count = serializers.IntegerField()
    unconverted_holdings_count = serializers.IntegerField()
    included_holding_count = serializers.IntegerField()
    excluded_holding_count = serializers.IntegerField()
    stale_fx_holdings_count = serializers.IntegerField()
    missing_fx_currencies = serializers.ListField(child=serializers.CharField())
    stale_fx_currencies = serializers.ListField(child=serializers.CharField())
    categories = _AllocationCategorySerializer(many=True)


class _GrowthSeriesPointSerializer(serializers.Serializer):
    date = serializers.CharField()
    total_aum = serializers.DecimalField(max_digits=20, decimal_places=2)
    valued_holdings_count = serializers.IntegerField()
    active_users_count = serializers.IntegerField()
    unconverted_holdings_count = serializers.IntegerField()


class AdminDashboardGrowthSerializer(serializers.Serializer):
    """Explicit response contract for GET /api/v1/admin/dashboard/growth/."""

    demo_mode = serializers.CharField()
    includes_demo_data = serializers.BooleanField()
    reporting_currency = serializers.CharField()
    start_date = serializers.CharField(allow_null=True)
    end_date = serializers.CharField()
    scope = serializers.CharField()
    valuation_nature = serializers.CharField()
    baseline_snapshot_count = serializers.IntegerField()
    active_holdings_count = serializers.IntegerField()
    missing_snapshot_holdings_count = serializers.IntegerField()
    unverified_valuation_count = serializers.IntegerField()
    missing_fx_holdings_count = serializers.IntegerField()
    is_complete = serializers.BooleanField()
    unconverted_series_points = serializers.IntegerField()
    series = _GrowthSeriesPointSerializer(many=True)


class AdminDashboardMarketDataSerializer(serializers.Serializer):
    """Explicit response contract for GET /api/v1/admin/dashboard/market-data/."""

    checked_at = serializers.CharField()
    scheduler_jobs = serializers.DictField()
    coverage_summary = serializers.DictField(child=serializers.IntegerField())
