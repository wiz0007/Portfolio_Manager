from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.users.models import User
from apps.users.validators import validate_user_password

DELETION_COOLDOWN_HOURS = 24


class UserService:
    """Service handling user account modifications, security settings, and profile operations."""

    @staticmethod
    def update_profile(
        user: User,
        *,
        full_name: str,
        preferred_currency: str | None = None,
        location: str | None = None,
        bio: str | None = None,
    ) -> User:
        """Update non-sensitive profile details and persist cleanly."""
        update_fields = ['full_name', 'updated_at']
        user.full_name = full_name.strip()

        if preferred_currency is not None:
            user.preferred_currency = preferred_currency.strip().upper()
            update_fields.append('preferred_currency')
        if location is not None:
            user.location = location.strip()
            update_fields.append('location')
        if bio is not None:
            user.bio = bio.strip()
            update_fields.append('bio')

        user.save(update_fields=update_fields)
        return user

    @staticmethod
    def request_account_deletion(user: User) -> User:
        """Schedule account deletion after a 24-hour undo cooldown window."""
        if user.is_superuser:
            raise ValidationError(
                'Superuser accounts cannot be self-deleted through account settings.'
            )

        now = timezone.now()
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            if not locked.is_active:
                raise ValidationError('This account is already inactive.')
            if locked.deletion_scheduled_for and now < locked.deletion_scheduled_for:
                return locked
            locked.deletion_requested_at = now
            locked.deletion_scheduled_for = now + timedelta(hours=DELETION_COOLDOWN_HOURS)
            locked.save(update_fields=['deletion_requested_at', 'deletion_scheduled_for', 'updated_at'])
            return locked

    @staticmethod
    def cancel_account_deletion(user: User) -> User:
        """Cancel a pending account deletion request if the 24-hour cooldown has not expired."""
        now = timezone.now()
        expired = False
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            if not locked.deletion_scheduled_for:
                raise ValidationError('There is no pending account deletion request to cancel.')
            if now >= locked.deletion_scheduled_for:
                if locked.is_active:
                    UserService._deactivate_expired_locked(locked)
                expired = True
            else:
                locked.deletion_requested_at = None
                locked.deletion_scheduled_for = None
                locked.save(update_fields=['deletion_requested_at', 'deletion_scheduled_for', 'updated_at'])
                return locked
        if expired:
            raise ValidationError('The 24-hour cancellation window has expired.')

    @staticmethod
    def _deactivate_expired_locked(locked: User) -> User:
        locked.is_active = False
        locked.session_version = (locked.session_version or 0) + 1
        locked.save(update_fields=['is_active', 'session_version', 'updated_at'])
        return locked

    @staticmethod
    def finalize_scheduled_deletion_if_due(user: User) -> bool:
        """Finalize deactivation atomically if an account passed its 24h cooldown timestamp."""
        if not user.deletion_scheduled_for or timezone.now() < user.deletion_scheduled_for:
            return False
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            if locked.deletion_scheduled_for and timezone.now() >= locked.deletion_scheduled_for:
                if locked.is_active:
                    UserService._deactivate_expired_locked(locked)
                return True
        return False

    @staticmethod
    def change_password(user: User, *, current_password: str, new_password: str) -> User:
        """Verify current password, enforce policy, update hash, and bump session_version."""
        if not user.check_password(current_password):
            raise ValidationError({'current_password': ['Current password is incorrect.']})
        validate_user_password(new_password, user=user)
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            locked.set_password(new_password)
            locked.session_version = (locked.session_version or 0) + 1
            locked.save(update_fields=['password', 'session_version', 'updated_at'])
            return locked

    @staticmethod
    def revoke_other_sessions(user: User) -> User:
        """Invalidate all other active sessions by incrementing session_version."""
        with transaction.atomic():
            locked = User.objects.select_for_update().get(pk=user.pk)
            locked.session_version = (locked.session_version or 0) + 1
            locked.save(update_fields=['session_version', 'updated_at'])
            return locked
