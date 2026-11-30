from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, HttpResponseServerError
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from . import supabase_auth
from .decorators import role_required
from .forms import LoginForm, ProgresoForm, RegistroForm, RutinaForm, RutinaItemFormSet
from .models import Maquina, Notificacion, RegistroProgreso, Rutina, RutinaEjercicio, Suscripcion, User
from .security import audit

R = User.Role


# ---------- Páginas generales ----------
def salud(request):
    """Health check para balanceadores de carga / monitoreo en la nube (no expone datos)."""
    return HttpResponse("ok", content_type="text/plain")



def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


# ---------- HU1: registro de GymUser + correo de confirmación ----------
def _enviar_confirmacion(request, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    url = request.build_absolute_uri(reverse("confirmar_email", args=[uid, token]))
    send_mail(
        "Confirma tu cuenta en GymFlow",
        f"Hola {user.nombre},\n\nConfirma tu cuenta ingresando a este enlace:\n{url}\n\n"
        "Si no creaste esta cuenta, ignora este mensaje.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


def registro(request):
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if User.objects.filter(email=d["email"]).exists():
            # Misma respuesta que un registro nuevo: evita enumerar correos registrados (OWASP A07).
            send_mail(
                "Intento de registro en GymFlow",
                "Alguien intentó registrar este correo, pero ya tienes una cuenta. Si fuiste tú, inicia sesión.",
                settings.DEFAULT_FROM_EMAIL, [d["email"]], fail_silently=True,
            )
        else:
            user = User.objects.create_user(
                email=d["email"], password=d["password1"], nombre=d["nombre"], role=R.GYMUSER,
                peso_inicial=d["peso_inicial"], altura=d["altura"], is_active=False,
            )
            if supabase_auth.activo():
                try:
                    supabase_auth.enviar_codigo(user.email)  # Supabase envía el correo con el código
                except supabase_auth.SupabaseError:
                    user.delete()
                    messages.error(request, "No pudimos enviar el correo de confirmación. Inténtalo de nuevo en unos minutos.")
                    return render(request, "registro.html", {"form": form})
            else:
                _enviar_confirmacion(request, user)
            audit(request, "REGISTRO", f"usuario={user.pk}", usuario=user)
        if supabase_auth.activo():
            request.session["confirmar_email"] = d["email"]
            return redirect("confirmar_codigo")
        return redirect("registro_enviado")
    return render(request, "registro.html", {"form": form})


def registro_enviado(request):
    return render(request, "registro_enviado.html")


def confirmar_email(request, uidb64, token):
    user = None
    try:
        user = User.objects.filter(pk=force_str(urlsafe_base64_decode(uidb64))).first()
    except (ValueError, TypeError, OverflowError):
        pass
    if user and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save(update_fields=["is_active"])
        audit(request, "EMAIL_CONFIRMADO", f"usuario={user.pk}", usuario=user)
        messages.success(request, "Cuenta confirmada. Ya puedes iniciar sesión.")
        return redirect("login")
    messages.error(request, "El enlace de confirmación no es válido o expiró.")
    return redirect("login")


class LoginVista(auth_views.LoginView):
    template_name = "registration/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        audit(self.request, "LOGIN_OK", usuario=form.get_user())
        return response


# ---------- Panel ----------
@login_required
def dashboard(request):
    u = request.user
    ctx = {}
    if u.role == R.GYMUSER:
        ctx["rutinas"] = Rutina.objects.filter(cliente=u, activa=True).select_related("entrenador")[:5]
        ctx["notificaciones"] = u.notificaciones.filter(leida=False)[:10]
    elif u.role == R.ENTRENADOR:
        ctx["n_clientes"] = User.objects.filter(rutinas__entrenador=u).distinct().count()
        ctx["rutinas"] = Rutina.objects.filter(entrenador=u).select_related("cliente")[:5]
    elif u.role == R.GYMESPACIO:
        ctx["suscripcion"] = u.suscripciones.first()
    return render(request, "dashboard.html", ctx)


@login_required
@require_POST
def notificaciones_leer(request):
    request.user.notificaciones.filter(leida=False).update(leida=True)
    return redirect("dashboard")


# ---------- HU2: tutoriales por máquina ----------
@login_required
def maquinas(request):
    q = request.GET.get("q", "").strip()[:100]
    qs = Maquina.objects.all()
    if q:
        qs = qs.filter(nombre__icontains=q)  # ORM parametrizado: sin SQL concatenado (OWASP A03)
    return render(request, "maquinas/lista.html", {"maquinas": qs, "q": q})


@login_required
def maquina_detalle(request, pk):
    return render(request, "maquinas/detalle.html", {"maquina": get_object_or_404(Maquina, pk=pk)})


# ---------- HU3: rutinas ----------
@role_required(R.GYMUSER, R.ENTRENADOR)
def rutinas(request):
    if request.user.role == R.ENTRENADOR:
        qs = Rutina.objects.filter(entrenador=request.user).select_related("cliente")
    else:
        qs = Rutina.objects.filter(cliente=request.user).select_related("entrenador")
    return render(request, "rutinas/lista.html", {"rutinas": qs})


@role_required(R.GYMUSER, R.ENTRENADOR)
def rutina_detalle(request, pk):
    # Solo el cliente dueño o el entrenador creador: evita IDOR (OWASP A01). Otros reciben 404.
    qs = Rutina.objects.filter(Q(cliente=request.user) | Q(entrenador=request.user)) \
        .select_related("cliente", "entrenador").prefetch_related("items__ejercicio__maquina")
    return render(request, "rutinas/detalle.html", {"rutina": get_object_or_404(qs, pk=pk)})


@role_required(R.ENTRENADOR)
def rutina_crear(request):
    form = RutinaForm(request.POST or None)
    formset = RutinaItemFormSet(request.POST or None, instance=Rutina())
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            rutina = form.save(commit=False)
            rutina.entrenador = request.user
            rutina.save()
            formset.instance = rutina
            for i, item in enumerate(formset.save(commit=False)):
                item.orden = i
                item.save()
            Notificacion.objects.create(usuario=rutina.cliente, mensaje=f"Nueva rutina asignada: {rutina.objetivo}")
        audit(request, "RUTINA_CREADA", f"rutina={rutina.pk} cliente={rutina.cliente_id}")
        messages.success(request, "Rutina creada y asignada correctamente.")
        return redirect("rutina_detalle", pk=rutina.pk)
    return render(request, "rutinas/form.html", {"form": form, "formset": formset})


# ---------- Bitácora de progreso ----------
@role_required(R.GYMUSER)
def registrar_progreso(request, item_id):
    item = get_object_or_404(
        RutinaEjercicio.objects.select_related("ejercicio", "rutina"),
        pk=item_id, rutina__cliente=request.user, rutina__activa=True,
    )
    form = ProgresoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        reg = form.save(commit=False)
        reg.cliente = request.user
        reg.item = item
        reg.save()
        messages.success(request, "Progreso registrado.")
        return redirect("bitacora")
    return render(request, "progreso/form.html", {"form": form, "item": item})


@role_required(R.GYMUSER)
def bitacora(request):
    registros = request.user.registros.select_related("item__ejercicio", "item__rutina")[:100]
    return render(request, "progreso/bitacora.html", {"registros": registros})


@role_required(R.ENTRENADOR)
def clientes(request):
    qs = User.objects.filter(role=R.GYMUSER, rutinas__entrenador=request.user).distinct().order_by("nombre")
    return render(request, "clientes/lista.html", {"clientes": qs})


@role_required(R.ENTRENADOR)
def revisar_progreso(request, cliente_id):
    base = User.objects.filter(role=R.GYMUSER, rutinas__entrenador=request.user).distinct()
    cliente = get_object_or_404(base, pk=cliente_id)  # solo clientes propios
    registros = RegistroProgreso.objects.filter(cliente=cliente, item__rutina__entrenador=request.user) \
        .select_related("item__ejercicio")[:100]
    return render(request, "clientes/progreso.html", {"cliente": cliente, "registros": registros})


# ---------- Versión Pro (GymEspacio) ----------
@role_required(R.GYMESPACIO)
def pro(request):
    return render(request, "pro/estado.html", {"suscripcion": request.user.suscripciones.first()})


@role_required(R.GYMESPACIO)
@require_POST
def pro_registro(request):
    actual = request.user.suscripciones.first()
    if actual and (actual.vigente or actual.estado == Suscripcion.Estado.PENDIENTE):
        messages.info(request, "Ya tienes una suscripción en curso.")
    else:
        Suscripcion.objects.create(gimnasio=request.user)
        audit(request, "PRO_REGISTRO")
        messages.success(request, "Registro Pro creado. Falta realizar el pago.")
    return redirect("pro")


@role_required(R.GYMESPACIO)
@require_POST
def pro_pago(request, pk):
    sus = get_object_or_404(Suscripcion, pk=pk, gimnasio=request.user, estado=Suscripcion.Estado.PENDIENTE)
    sus.registrar_pago()
    audit(request, "PRO_PAGO_SIMULADO", f"suscripcion={sus.pk}")
    messages.success(request, "Pago simulado registrado. Membresía activa por 30 días.")
    return redirect("pro")


# ---------- Manejo de errores (sin filtrar detalles internos, OWASP A05/A09) ----------
def error_403(request, exception=None):
    return render(request, "403.html", status=403)


def error_404(request, exception=None):
    return render(request, "404.html", status=404)


def error_500(request):
    return HttpResponseServerError(render_to_string("500.html"))
