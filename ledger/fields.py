from django.core.exceptions import ValidationError
from django.db import models


class _WholeCents:
    """Avoid Django's implicit int(12.99) truncation on the ORM write path."""

    signed = False

    def to_python(self, value):
        if value is None or type(value) is int:
            return value
        if isinstance(value, str):
            digits = value.removeprefix("-") if self.signed else value
            if digits.isascii() and digits.isdecimal():
                return int(value)
        raise ValidationError("Enter whole CAD cents.")

    def get_prep_value(self, value):
        return super().get_prep_value(self.to_python(value))


class CentsField(_WholeCents, models.PositiveBigIntegerField):
    pass


class SignedCentsField(_WholeCents, models.BigIntegerField):
    signed = True
