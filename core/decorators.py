from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .security import audit


def role_required(*roles):
    """Control de acceso por rol (OWASP A01). Siempre exige sesión iniciada."""
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                audit(request, "ACCESO_DENEGADO", f"{request.path} rol={request.user.role}")
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
