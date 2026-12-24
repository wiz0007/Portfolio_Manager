import uuid

from django.conf import settings
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.users.validators import validate_user_password


class UserManager(BaseUserManager):
    """Custom manager for the User model with email as unique identifier."""

    def create_user(self, email: str, password: str | None = None, full_name: str = "", **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        is_demo = bool(extra_fields.get('is_demo', False))
        if is_demo and (extra_fields.get('is_staff') or extra_fields.get('is_superuser')):
            raise ValueError("Demo accounts cannot have staff or superuser privileges.")
        email = self.normalize_email(email)
        user = self.model(email=email, full_name=full_name, **extra_fields)
        if password is not None and password != "":
            validate_user_password(password, user=user)
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, full_name: str = "", **extra_fields):
        if extra_fields.get('is_demo'):
            raise ValueError("Demo accounts cannot be superusers.")
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, password, full_name=full_name, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom user model where email is the unique identifier for authentication.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True, max_length=255, verbose_name="email address")
    full_name = models.CharField(max_length=255, verbose_name="full name")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False, db_index=True)
    preferred_currency = models.CharField(max_length=10, default='INR')
    location = models.CharField(max_length=120, blank=True, default='')
    bio = models.CharField(max_length=280, blank=True, default='')
    email_verified_at = models.DateTimeField(null=True, blank=True, verbose_name="email verified at")
    last_activity_at = models.DateTimeField(null=True, blank=True, db_index=True)
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    deletion_scheduled_for = models.DateTimeField(null=True, blank=True, db_index=True)
    session_version = models.PositiveIntegerField(default=0)
    date_joined = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        verbose_name = 'user'
        verbose_name_plural = 'users'
        ordering = ['-date_joined']
        indexes = [
            models.Index(fields=['is_active', 'is_staff'], name='usr_act_staff_idx'),
            models.Index(fields=['email_verified_at'], name='usr_verified_at_idx'),
            models.Index(fields=['-date_joined'], name='usr_joined_desc_idx'),
        ]
        constraints = [
            models.UniqueConstraint(Lower('email'), name='uniq_user_email_lower'),
        ]

    def __str__(self):
        return self.email

    @property
    def is_email_verified(self) -> bool:
        return self.email_verified_at is not None

    def _session_auth_hmac_value(self) -> str:
        # Preserve exact compatibility with existing version-0 sessions.
        if getattr(self, 'session_version', 0) == 0:
            return self.password
        return f"{self.password}:{self.session_version}"

    def _get_session_auth_hash(self, secret=None) -> str:
        key_salt = 'django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash'
        return salted_hmac(
            key_salt,
            self._session_auth_hmac_value(),
            secret=secret or settings.SECRET_KEY,
            algorithm='sha256',
        ).hexdigest()

    def get_session_auth_hash(self) -> str:
        return self._get_session_auth_hash()

    def get_session_auth_fallback_hash(self):
        for fallback_secret in getattr(settings, 'SECRET_KEY_FALLBACKS', ()):
            yield self._get_session_auth_hash(secret=fallback_secret)

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email)
        if self.is_demo and (self.is_staff or self.is_superuser):
            raise ValidationError("Demo accounts cannot hold staff or superuser privileges.")

    def save(self, *args, **kwargs):
        if self.is_demo and (self.is_staff or self.is_superuser):
            raise ValidationError("Demo accounts cannot hold staff or superuser privileges.")
        super().save(*args, **kwargs)
