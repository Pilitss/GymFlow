from django import forms
from django.contrib import messages
from django.core.cache import cache
from django.shortcuts import redirect, render

from . import supabase_auth
from .models import User
from .security import audit, get_client_ip

MAX_INTENTOS = 5
BLOQUEO_SEGUNDOS = 15 * 60


class CodigoForm(forms.Form):
    email = forms.EmailField(label="Correo")
    codigo = forms.RegexField(regex=r"^\d{6,8}$", label="Código recibido por correo", max_length=8,
                              error_messages={"invalid": "Ingresa el código numérico del correo."})

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


def confirmar_codigo(request):
    if not supabase_auth.activo():
        return redirect("login")
    form = CodigoForm(request.POST or None, initial={"email": request.session.get("confirmar_email", "")})
    if request.method == "POST" and form.is_valid():
        email, codigo = form.cleaned_data["email"], form.cleaned_data["codigo"]
        clave = f"codigofail:{get_client_ip(request)}:{email}"
        if cache.get(clave, 0) >= MAX_INTENTOS:
            audit(request, "CODIGO_BLOQUEADO", f"correo={email[:80]}")
            form.add_error(None, "Demasiados intentos. Inténtalo nuevamente en 15 minutos.")
        else:
            try:
                valido = supabase_auth.verificar_codigo(email, codigo)
            except supabase_auth.SupabaseError:
                valido = None
                form.add_error(None, "No pudimos verificar el código ahora. Inténtalo de nuevo en unos minutos.")
            if valido:
                cache.delete(clave)
                user = User.objects.filter(email=email).first()
                if user:
                    user.is_active = True
                    user.save(update_fields=["is_active"])
                    audit(request, "EMAIL_CONFIRMADO", f"usuario={user.pk} via=supabase", usuario=user)
                request.session.pop("confirmar_email", None)
                messages.success(request, "Cuenta confirmada. Ya puedes iniciar sesión.")
                return redirect("login")
            if valido is False:
                cache.set(clave, cache.get(clave, 0) + 1, BLOQUEO_SEGUNDOS)
                form.add_error(None, "Código incorrecto o vencido.")
    return render(request, "confirmar_codigo.html", {"form": form})
