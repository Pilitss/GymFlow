from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory

from .models import RegistroProgreso, Rutina, RutinaEjercicio, User
from .security import audit, get_client_ip

MAX_INTENTOS = 5
BLOQUEO_SEGUNDOS = 15 * 60


class RegistroForm(forms.Form):
    """HU1: correo, contraseña, peso inicial y altura. El rol NO es un campo (evita escalada de privilegios)."""
    nombre = forms.CharField(max_length=100)
    email = forms.EmailField(max_length=254, label="Correo")
    password1 = forms.CharField(widget=forms.PasswordInput, label="Contraseña", strip=False)
    password2 = forms.CharField(widget=forms.PasswordInput, label="Repetir contraseña", strip=False)
    peso_inicial = forms.FloatField(min_value=20, max_value=400, label="Peso inicial (kg)")
    altura = forms.FloatField(min_value=100, max_value=250, label="Altura (cm)")

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_nombre(self):
        return self.cleaned_data["nombre"].strip()

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "Las contraseñas no coinciden.")
            else:
                try:
                    validate_password(p1, user=User(email=data.get("email", ""), nombre=data.get("nombre", "")))
                except ValidationError as e:
                    self.add_error("password1", e)
        return data


class LoginForm(AuthenticationForm):
    """Login con límite de intentos fallidos por IP + correo (OWASP A07)."""

    def clean(self):
        email = (self.data.get("username") or "").strip().lower()
        key = f"loginfail:{get_client_ip(self.request)}:{email}"
        if cache.get(key, 0) >= MAX_INTENTOS:
            audit(self.request, "LOGIN_BLOQUEADO", f"correo={email[:80]}")
            raise ValidationError("Demasiados intentos fallidos. Intenta nuevamente en 15 minutos.", code="bloqueado")
        try:
            data = super().clean()
        except ValidationError:
            cache.set(key, cache.get(key, 0) + 1, BLOQUEO_SEGUNDOS)
            audit(self.request, "LOGIN_FALLIDO", f"correo={email[:80]}")
            raise
        cache.delete(key)
        return data


class RutinaForm(forms.ModelForm):
    """HU3: el entrenador elige cliente y objetivo."""

    class Meta:
        model = Rutina
        fields = ["cliente", "objetivo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = User.objects.filter(role=User.Role.GYMUSER, is_active=True).order_by("nombre")
        self.fields["cliente"].label_from_instance = lambda u: f"{u.nombre} ({u.email})"


RutinaItemFormSet = inlineformset_factory(
    Rutina, RutinaEjercicio,
    fields=("ejercicio", "series", "repeticiones"),
    extra=3, min_num=1, validate_min=True, can_delete=False,
)


class ProgresoForm(forms.ModelForm):
    class Meta:
        model = RegistroProgreso
        fields = ["series_realizadas", "repeticiones_realizadas", "peso_corporal", "notas"]
        labels = {"peso_corporal": "Peso corporal hoy (kg, opcional)"}

    def clean_peso_corporal(self):
        v = self.cleaned_data.get("peso_corporal")
        if v is not None and not (20 <= v <= 400):
            raise ValidationError("El peso debe estar entre 20 y 400 kg.")
        return v
