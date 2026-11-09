import uuid
from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from .fields import EncryptedFloatField
from .validators import url_embebida, validar_url_video


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _crear(self, email, password, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._crear(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", User.Role.ADMIN)
        return self._crear(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        GYMUSER = "GYMUSER", "GymUser"
        ENTRENADOR = "ENTRENADOR", "Entrenador personal"
        GYMESPACIO = "GYMESPACIO", "GymEspacio (gimnasio)"
        ADMIN = "ADMIN", "Administrador"

    email = models.EmailField(unique=True)
    nombre = models.CharField(max_length=100)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.GYMUSER)
    especialidad = models.CharField(max_length=100, blank=True)
    # Datos sensibles cifrados en la BD (Ley 19.628 / 21.719)
    peso_inicial = EncryptedFloatField(null=True, blank=True)  # kg
    altura = EncryptedFloatField(null=True, blank=True)        # cm
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nombre"]

    def __str__(self):
        return f"{self.nombre} <{self.email}>"


class Maquina(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(max_length=2000)
    video_url = models.URLField(blank=True, validators=[validar_url_video])

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre

    @property
    def embed_url(self):
        return url_embebida(self.video_url)


class Ejercicio(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.CharField(max_length=300, blank=True)
    maquina = models.ForeignKey(Maquina, null=True, blank=True, on_delete=models.SET_NULL, related_name="ejercicios")

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Rutina(models.Model):
    entrenador = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rutinas_creadas")
    cliente = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rutinas")
    objetivo = models.CharField(max_length=120)
    fecha = models.DateField(default=timezone.localdate)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.objetivo} - {self.cliente.nombre}"


class RutinaEjercicio(models.Model):
    rutina = models.ForeignKey(Rutina, on_delete=models.CASCADE, related_name="items")
    ejercicio = models.ForeignKey(Ejercicio, on_delete=models.PROTECT)
    series = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    repeticiones = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(100)])
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.ejercicio} {self.series}x{self.repeticiones}"


class RegistroProgreso(models.Model):
    cliente = models.ForeignKey(User, on_delete=models.CASCADE, related_name="registros")
    item = models.ForeignKey(RutinaEjercicio, on_delete=models.CASCADE, related_name="registros")
    fecha = models.DateTimeField(default=timezone.now)
    series_realizadas = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(20)])
    repeticiones_realizadas = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(200)])
    peso_corporal = EncryptedFloatField(null=True, blank=True)  # kg, cifrado
    notas = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-fecha"]


class Notificacion(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notificaciones")
    mensaje = models.CharField(max_length=200)
    leida = models.BooleanField(default=False)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]


class Suscripcion(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de pago"
        ACTIVA = "ACTIVA", "Activa"
        VENCIDA = "VENCIDA", "Vencida"

    gimnasio = models.ForeignKey(User, on_delete=models.CASCADE, related_name="suscripciones")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    vigente_hasta = models.DateField(null=True, blank=True)
    referencia_pago = models.CharField(max_length=36, blank=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]

    @property
    def vigente(self):
        return self.estado == self.Estado.ACTIVA and self.vigente_hasta and self.vigente_hasta >= timezone.localdate()

    def registrar_pago(self, dias=30):
        """Pago SIMULADO. No se almacenan datos de tarjeta; en producción lo haría un PSP (p. ej. Webpay)."""
        self.estado = self.Estado.ACTIVA
        self.vigente_hasta = timezone.localdate() + timedelta(days=dias)
        self.referencia_pago = str(uuid.uuid4())
        self.save()


class AuditLog(models.Model):
    usuario = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=60)
    detalle = models.CharField(max_length=255, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha"]
