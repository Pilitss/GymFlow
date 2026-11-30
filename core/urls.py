from django.urls import path
from django.contrib.auth.views import LogoutView

from . import chat_views, supabase_views, views

urlpatterns = [
    path("", views.home, name="home"),
    path("salud/", views.salud, name="salud"),
    path("registro/", views.registro, name="registro"),
    path("registro/enviado/", views.registro_enviado, name="registro_enviado"),
    path("confirmar/<uidb64>/<token>/", views.confirmar_email, name="confirmar_email"),
    path("confirmar-codigo/", supabase_views.confirmar_codigo, name="confirmar_codigo"),
    path("ingresar/", views.LoginVista.as_view(), name="login"),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("panel/", views.dashboard, name="dashboard"),
    path("notificaciones/leer/", views.notificaciones_leer, name="notificaciones_leer"),
    path("maquinas/", views.maquinas, name="maquinas"),
    path("maquinas/<int:pk>/", views.maquina_detalle, name="maquina_detalle"),
    path("rutinas/", views.rutinas, name="rutinas"),
    path("rutinas/nueva/", views.rutina_crear, name="rutina_crear"),
    path("rutinas/<int:pk>/", views.rutina_detalle, name="rutina_detalle"),
    path("progreso/registrar/<int:item_id>/", views.registrar_progreso, name="registrar_progreso"),
    path("bitacora/", views.bitacora, name="bitacora"),
    path("clientes/", views.clientes, name="clientes"),
    path("clientes/<int:cliente_id>/progreso/", views.revisar_progreso, name="revisar_progreso"),
    path("asistente/", chat_views.chat, name="chat"),
    path("asistente/enviar/", chat_views.chat_enviar, name="chat_enviar"),
    path("pro/", views.pro, name="pro"),
    path("pro/registro/", views.pro_registro, name="pro_registro"),
    path("pro/<int:pk>/pago/", views.pro_pago, name="pro_pago"),
]
