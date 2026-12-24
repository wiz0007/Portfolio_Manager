from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import serializers

from apps.users.validators import validate_user_password

User = get_user_model()
_DUMMY_PASSWORD_HASH = make_password('__constant_time_dummy_secret__')

class UserSerializer(serializers.ModelSerializer):
    """Serializer for public user profile representation."""

    is_email_verified = serializers.BooleanField(read_only=True)
    portfolios_count = serializers.SerializerMethodField()
    active_investments_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'full_name',
            'email',
            'preferred_currency',
            'location',
            'bio',
            'date_joined',
            'last_login',
            'last_activity_at',
            'is_active',
            'is_email_verified',
            'email_verified_at',
            'deletion_requested_at',
            'deletion_scheduled_for',
            'portfolios_count',
            'active_investments_count',
        )
        read_only_fields = (
            'id',
            'email',
            'date_joined',
            'last_login',
            'last_activity_at',
            'is_active',
            'is_email_verified',
            'email_verified_at',
            'deletion_requested_at',
            'deletion_scheduled_for',
            'portfolios_count',
            'active_investments_count',
        )

    def get_portfolios_count(self, obj) -> int:
        annotated = getattr(obj, '_portfolios_count', None)
        if annotated is not None:
            return annotated
        from apps.portfolios.models import Portfolio
        return Portfolio.objects.filter(user=obj, is_archived=False).count()

    def get_active_investments_count(self, obj) -> int:
        annotated = getattr(obj, '_active_investments_count', None)
        if annotated is not None:
            return annotated
        from apps.assets.models.investment import Investment
        return Investment.objects.filter(user=obj, is_active=True, is_visible=True).count()


class RegisterSerializer(serializers.Serializer):
    """Serializer for user registration with strict validation."""

    full_name = serializers.CharField(
        max_length=255,
        min_length=2,
        required=True,
        trim_whitespace=True,
        error_messages={
            'required': 'Full name is required.',
            'blank': 'Full name cannot be blank.',
            'min_length': 'Full name must be at least 2 characters.',
        }
    )
    email = serializers.EmailField(
        required=True,
        error_messages={
            'required': 'Email address is required.',
            'invalid': 'Enter a valid email address.',
        }
    )
    password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
        style={'input_type': 'password'},
        error_messages={
            'required': 'Password is required.',
            'blank': 'Password cannot be blank.',
        }
    )
    password_confirmation = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
        style={'input_type': 'password'},
        error_messages={
            'required': 'Password confirmation is required.',
            'blank': 'Password confirmation cannot be blank.',
        }
    )

    def validate_email(self, value):
        normalized_email = User.objects.normalize_email(value).lower()
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError('A user with this email address already exists.')
        return normalized_email

    def validate(self, attrs):
        password = attrs.get('password')
        password_confirmation = attrs.get('password_confirmation')

        if password != password_confirmation:
            raise serializers.ValidationError({
                'password_confirmation': 'Passwords do not match.'
            })

        # Validate password strength using centralized password policy + personal attribute similarity
        candidate_user = User(
            email=attrs.get('email', ''),
            full_name=attrs.get('full_name', ''),
        )
        try:
            validate_user_password(password, user=candidate_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                'password': list(exc.messages)
            }) from exc

        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirmation')
        try:
            user = User.objects.create_user(
                email=validated_data['email'],
                password=validated_data['password'],
                full_name=validated_data['full_name'],
            )
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {'email': 'A user with this email address already exists.'}
            ) from exc
        return user


class LoginSerializer(serializers.Serializer):
    """Serializer for user login verification."""

    email = serializers.EmailField(
        required=True,
        error_messages={
            'required': 'Email is required.',
            'invalid': 'Enter a valid email address.',
        }
    )
    password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
        style={'input_type': 'password'},
        error_messages={
            'required': 'Password is required.',
            'blank': 'Password cannot be blank.',
        }
    )

    def validate(self, attrs):
        email = User.objects.normalize_email(attrs.get('email')).lower()
        password = attrs.get('password')

        # Generic authentication failure message as per FR-02 security requirements
        auth_error_message = 'Invalid email or password.'

        user_obj = User.objects.filter(email__iexact=email).first()
        if user_obj is None:
            # Execute constant-work hash check so nonexistent emails cannot be timed.
            check_password(password, _DUMMY_PASSWORD_HASH)
            raise serializers.ValidationError({'detail': auth_error_message})

        if not user_obj.check_password(password):
            raise serializers.ValidationError({'detail': auth_error_message})

        from apps.users.services.user_service import UserService
        if UserService.finalize_scheduled_deletion_if_due(user_obj) or not user_obj.is_active:
            raise serializers.ValidationError({'detail': 'This account is inactive.'})

        attrs['user'] = user_obj
        return attrs
