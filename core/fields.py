"""Campo que cifra el valor antes de guardarlo en la base de datos (Fernet: AES + HMAC)."""
from cryptography.fernet import Fernet, InvalidToken
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def _fernet():
    return Fernet(settings.FIELD_ENCRYPTION_KEY.encode())


class EncryptedFloatField(models.TextField):
    description = "Número decimal cifrado con Fernet"

    def from_db_value(self, value, expression, connection):
        if value is None or value == "":
            return None
        try:
            return float(_fernet().decrypt(value.encode()).decode())
        except (InvalidToken, ValueError):
            return None

    def to_python(self, value):
        if value is None or value == "":
            return None
        if isinstance(value, float):
            return value
        try:
            return float(value)
        except (TypeError, ValueError):
            raise ValidationError("Ingresa un número válido.")

    def get_prep_value(self, value):
        if value is None or value == "":
            return None
        return _fernet().encrypt(str(float(value)).encode()).decode()

    def formfield(self, **kwargs):
        defaults = {"form_class": forms.FloatField}
        defaults.update(kwargs)
        return models.Field.formfield(self, **defaults)
