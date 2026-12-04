from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.users.services.password_reset import PasswordResetService
from apps.users.validators import validate_user_password


class PasswordResetRequestSerializer(serializers.Serializer):
    """Serializer for initiating a password reset request."""

    email = serializers.EmailField(
        required=True,
        error_messages={
            'required': 'Email address is required.',
            'invalid': 'Enter a valid email address.',
        },
    )


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Serializer for validating reset credentials and setting a new password."""

    uid = serializers.CharField(
        required=True,
        allow_blank=False,
        error_messages={
            'required': 'Reset link identifier is required.',
            'blank': 'Reset link identifier is invalid.',
        },
    )
    token = serializers.CharField(
        required=True,
        allow_blank=False,
        error_messages={
            'required': 'Reset token is required.',
            'blank': 'Reset token is invalid.',
        },
    )
    new_password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
        style={'input_type': 'password'},
        error_messages={
            'required': 'New password is required.',
            'blank': 'New password cannot be blank.',
        },
    )
    confirm_password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
        style={'input_type': 'password'},
        error_messages={
            'required': 'Password confirmation is required.',
            'blank': 'Password confirmation cannot be blank.',
        },
    )

    def validate(self, attrs):
        user = self.context.get('reset_user')
        if user is None:
            user = PasswordResetService.validate_reset_token(attrs['uid'], attrs['token'])
        if user is None:
            raise serializers.ValidationError({
                'detail': 'Password reset link is invalid or has expired.',
            })

        new_password = attrs['new_password']
        confirm_password = attrs['confirm_password']

        if new_password != confirm_password:
            raise serializers.ValidationError({
                'confirm_password': 'Passwords do not match.',
            })

        try:
            validate_user_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                'new_password': list(exc.messages),
            }) from exc

        attrs['user'] = user
        return attrs
