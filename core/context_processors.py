def notificaciones(request):
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        try:
            return {"n_no_leidas": user.notificaciones.filter(leida=False).count()}
        except Exception:  # nunca romper una página por el contador
            pass
    return {"n_no_leidas": 0}
