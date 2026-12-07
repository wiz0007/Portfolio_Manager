"""Serializers for Sprint 1 & Sprint 2 Admin Panel APIs."""
from rest_framework import serializers

from apps.admin_panel.models import AdminAuditLog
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
            'base_currency': fin.get('base_currency', 'INR'),
            'valuation_status': fin.get('valuation_status', 'NO_HOLDINGS'),
            'unconverted_holdings_count': fin.get('unconverted_holdings_count', 0),
            'missing_valuation_count': fin.get('missing_valuation_count', 0),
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
            'created_at': inv.created_at.isoformat() if inv.created_at else None,
            'acquisition_date': acq_date.isoformat() if acq_date else None,
            'asset_details': serialized_details,
        }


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
