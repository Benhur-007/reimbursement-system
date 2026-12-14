from django.core.exceptions import ValidationError
from django.db import models


class CentsField(models.PositiveBigIntegerField):
    """Avoid Django's implicit int(12.99) truncation on the ORM write path."""

    def to_python(self, value):
        if value is None or type(value) is int:
            return value
        if isinstance(value, str) and value.isascii() and value.isdecimal():
            return int(value)
        raise ValidationError("Enter whole CAD cents.")

    def get_prep_value(self, value):
        return super().get_prep_value(self.to_python(value))
