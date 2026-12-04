import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


def validate_user_password(password: str, user=None) -> None:
    """
    Validate a password against Django's centralized AUTH_PASSWORD_VALIDATORS
    (including personal attribute similarity when user is supplied).
    """
    validate_password(password, user=user)


class PortfolioPasswordPolicyValidator:
    """
    Centralized Portfolio Manager password policy validator:
    - Maximum 128 characters (minimum 8 enforced by MinimumLengthValidator)
    - At least one uppercase English letter (A-Z)
    - At least one numeric digit (0-9)
    - At least one special character (any character that is not an ASCII letter or digit)
    """

    def __init__(self, max_length: int = 128):
        self.max_length = max_length

    def validate(self, password: str, user=None) -> None:
        errors: list[ValidationError] = []

        if len(password) > self.max_length:
            errors.append(
                ValidationError(
                    _('Password cannot exceed %(max_length)d characters.'),
                    code='password_too_long',
                    params={'max_length': self.max_length},
                )
            )

        if not re.search(r'[A-Z]', password):
            errors.append(
                ValidationError(
                    _('Password must contain at least one uppercase letter (A-Z).'),
                    code='password_no_upper',
                )
            )

        if not re.search(r'[0-9]', password):
            errors.append(
                ValidationError(
                    _('Password must contain at least one numeric digit (0-9).'),
                    code='password_no_number',
                )
            )

        if not re.search(r'[^A-Za-z0-9]', password):
            errors.append(
                ValidationError(
                    _('Password must contain at least one special character.'),
                    code='password_no_special',
                )
            )

        if errors:
            raise ValidationError(errors)

    def get_help_text(self) -> str:
        return _(
            'Your password must be 8-%(max_length)d characters long and include at least '
            'one uppercase letter (A-Z), one number (0-9), and one special character.'
        ) % {'max_length': self.max_length}
