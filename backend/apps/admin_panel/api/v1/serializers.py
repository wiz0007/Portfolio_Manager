"""Serializers for Sprint 1 Admin Panel foundation APIs."""
from rest_framework import serializers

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
