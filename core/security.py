import logging

logger = logging.getLogger("gymflow.security")


def get_client_ip(request):
    # Si se despliega detrás de un proxy confiable, configurar el proxy para fijar REMOTE_ADDR.
    return request.META.get("REMOTE_ADDR")


def audit(request, accion, detalle="", usuario=None):
    """Registra eventos de seguridad (login, accesos denegados, etc.) sin guardar secretos."""
    from .models import AuditLog

    user = usuario
    if user is None:
        u = getattr(request, "user", None)
        user = u if (u is not None and u.is_authenticated) else None
    ip = get_client_ip(request)
    AuditLog.objects.create(usuario=user, accion=accion, detalle=detalle[:255], ip=ip)
    logger.info("accion=%s usuario=%s ip=%s detalle=%s", accion, getattr(user, "pk", None), ip, detalle[:120])
