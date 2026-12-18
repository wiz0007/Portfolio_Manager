from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.portfolios.models.portfolio import SUPPORTED_CURRENCIES

User = get_user_model()


class UserProfileUpdateSerializer(serializers.Serializer):
    """
    Serializer for updating the authenticated user's profile.
    Allows updating non-sensitive personal profile fields while ignoring
    sensitive fields like email, is_staff, is_active, or password.
    """

    full_name = serializers.CharField(
        max_length=255,
        min_length=2,
        required=True,
        trim_whitespace=True,
        error_messages={
            'required': 'Full name is required.',
            'blank': 'Full name cannot be blank.',
            'min_length': 'Full name must be at least 2 characters.',
            'max_length': 'Full name cannot exceed 255 characters.',
        },
    )
    preferred_currency = serializers.ChoiceField(
        choices=[(c, c) for c in SUPPORTED_CURRENCIES],
        required=False,
    )
    location = serializers.CharField(
        max_length=120,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    bio = serializers.CharField(
        max_length=280,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )

    def validate_full_name(self, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise serializers.ValidationError('Full name cannot be blank.')
        if len(trimmed) < 2:
            raise serializers.ValidationError('Full name must be at least 2 characters.')
        return trimmed


class AccountDeletionRequestSerializer(serializers.Serializer):
    """Require explicit typed 'delete' confirmation to initiate 24-hour deletion cooldown."""

    confirmation = serializers.CharField(
        required=True,
        trim_whitespace=True,
        error_messages={
            'required': 'Please type delete to confirm account deletion.',
            'blank': 'Please type delete to confirm account deletion.',
        },
    )

    def validate_confirmation(self, value: str) -> str:
        if value.strip().lower() != 'delete':
            raise serializers.ValidationError('Type "delete" to confirm account deletion.')
        return value.strip().lower()


class ChangePasswordSerializer(serializers.Serializer):
    """Validate current and replacement passwords for authenticated password change."""

    current_password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': ['New passwords do not match.']})
        return attrs
