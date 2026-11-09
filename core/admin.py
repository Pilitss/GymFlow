from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import AuditLog, Ejercicio, Maquina, Notificacion, RegistroProgreso, Rutina, RutinaEjercicio, Suscripcion, User


class CrearUsuarioForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email", "nombre", "role")


class EditarUsuarioForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = EditarUsuarioForm
    add_form = CrearUsuarioForm
    ordering = ("email",)
    list_display = ("email", "nombre", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("email", "nombre")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Perfil", {"fields": ("nombre", "role", "especialidad", "peso_inicial", "altura")}),
        ("Permisos", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "nombre", "role", "password1", "password2")}),)


class ItemInline(admin.TabularInline):
    model = RutinaEjercicio
    extra = 0


@admin.register(Rutina)
class RutinaAdmin(admin.ModelAdmin):
    list_display = ("objetivo", "cliente", "entrenador", "fecha", "activa")
    inlines = [ItemInline]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("fecha", "accion", "usuario", "ip", "detalle")
    list_filter = ("accion",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


admin.site.register([Maquina, Ejercicio, Suscripcion, RegistroProgreso, Notificacion])
