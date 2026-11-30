"""Envío y verificación del código de confirmación de correo mediante Supabase Auth.

Django sigue siendo el sistema de usuarios; Supabase solo envía el correo y valida el código.
Se activa únicamente si existen las variables de entorno SUPABASE_URL y SUPABASE_ANON_KEY.
La contraseña real del usuario NO se envía a Supabase (se usa una aleatoria).
"""
import json
import os
import secrets
import urllib.error
import urllib.request

TIMEOUT = 10


class SupabaseError(Exception):
    pass


def _config():
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    return url, key


def activo():
    url, key = _config()
    return bool(url and key)


def _post(ruta, payload):
    url, key = _config()
    req = urllib.request.Request(
        f"{url}/auth/v1/{ruta}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"apikey": key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SupabaseError("No se pudo contactar a Supabase.") from e


def enviar_codigo(email):
    """Crea el usuario en Supabase y le envía el correo con el código de confirmación."""
    estado = _post("signup", {"email": email, "password": secrets.token_urlsafe(24)})
    if estado != 200:
        raise SupabaseError(f"Supabase respondió {estado} al enviar el código.")


def verificar_codigo(email, codigo):
    """True si el código es válido para ese correo; False si es incorrecto o expiró."""
    estado = _post("verify", {"type": "signup", "email": email, "token": codigo})
    if estado == 200:
        return True
    if estado in (400, 401, 403, 404, 410, 422):
        return False
    raise SupabaseError(f"Supabase respondió {estado} al verificar.")
