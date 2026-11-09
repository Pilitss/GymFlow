from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.contrib.auth.tokens import default_token_generator

from .models import Ejercicio, Maquina, Rutina, RutinaEjercicio, User

CLAVE = "Clave-Segura#2026"


def crear(email, rol, **kw):
    return User.objects.create_user(email=email, password=CLAVE, nombre=email.split("@")[0], role=rol, **kw)


class RegistroTests(TestCase):
    def datos(self, **kw):
        d = {"nombre": "Ana", "email": "ana@example.com", "password1": CLAVE, "password2": CLAVE,
             "peso_inicial": "60", "altura": "165"}
        d.update(kw)
        return d

    def test_registro_envia_correo_y_queda_inactivo(self):
        r = self.client.post(reverse("registro"), self.datos())
        self.assertEqual(r.status_code, 302)
        u = User.objects.get(email="ana@example.com")
        self.assertFalse(u.is_active)
        self.assertEqual(u.role, User.Role.GYMUSER)
        self.assertEqual(len(mail.outbox), 1)

    def test_no_se_puede_elegir_rol(self):
        self.client.post(reverse("registro"), self.datos(role="ADMIN"))
        self.assertEqual(User.objects.get(email="ana@example.com").role, User.Role.GYMUSER)

    def test_contrasena_debil_rechazada(self):
        r = self.client.post(reverse("registro"), self.datos(password1="12345678", password2="12345678"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email="ana@example.com").exists())

    def test_confirmacion_activa_cuenta(self):
        u = crear("b@example.com", User.Role.GYMUSER, is_active=False)
        url = reverse("confirmar_email", args=[urlsafe_base64_encode(force_bytes(u.pk)), default_token_generator.make_token(u)])
        self.client.get(url)
        u.refresh_from_db()
        self.assertTrue(u.is_active)

    def test_correo_existente_no_revela_informacion(self):
        crear("ya@example.com", User.Role.GYMUSER)
        r = self.client.post(reverse("registro"), self.datos(email="ya@example.com"))
        self.assertRedirects(r, reverse("registro_enviado"))


class SeguridadTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ent = crear("ent@example.com", User.Role.ENTRENADOR)
        self.c1 = crear("c1@example.com", User.Role.GYMUSER)
        self.c2 = crear("c2@example.com", User.Role.GYMUSER)
        maq = Maquina.objects.create(nombre="Prensa", descripcion="x")
        self.ej = Ejercicio.objects.create(nombre="Prensa", maquina=maq)

    def _rutina(self, objetivo="Fuerza"):
        r = Rutina.objects.create(entrenador=self.ent, cliente=self.c1, objetivo=objetivo)
        RutinaEjercicio.objects.create(rutina=r, ejercicio=self.ej, series=3, repeticiones=10)
        return r

    def test_gymuser_no_puede_crear_rutinas(self):
        self.client.login(username="c1@example.com", password=CLAVE)
        self.assertEqual(self.client.get(reverse("rutina_crear")).status_code, 403)

    def test_requiere_login(self):
        r = self.client.get(reverse("rutinas"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/ingresar/", r["Location"])

    def test_idor_rutina_ajena_da_404(self):
        r = self._rutina()
        self.client.login(username="c2@example.com", password=CLAVE)
        self.assertEqual(self.client.get(reverse("rutina_detalle", args=[r.pk])).status_code, 404)

    def test_xss_se_escapa(self):
        r = self._rutina(objetivo="<script>alert(1)</script>")
        self.client.login(username="c1@example.com", password=CLAVE)
        html = self.client.get(reverse("rutina_detalle", args=[r.pk])).content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_entrenador_no_ve_progreso_de_cliente_ajeno(self):
        self.client.login(username="ent@example.com", password=CLAVE)
        self.assertEqual(self.client.get(reverse("revisar_progreso", args=[self.c2.pk])).status_code, 404)

    def test_bloqueo_tras_intentos_fallidos(self):
        for _ in range(5):
            self.client.post(reverse("login"), {"username": "c1@example.com", "password": "mala"})
        self.client.post(reverse("login"), {"username": "c1@example.com", "password": CLAVE})
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_health_check_publico(self):
        r = self.client.get(reverse("salud"))
        self.assertEqual((r.status_code, r.content), (200, b"ok"))

    def test_cabeceras_de_seguridad(self):
        r = self.client.get(reverse("home"))
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy"])


class DatosTests(TestCase):
    def test_peso_se_guarda_cifrado(self):
        u = crear("p@example.com", User.Role.GYMUSER, peso_inicial=70.5, altura=170.0)
        with connection.cursor() as cur:
            cur.execute("SELECT peso_inicial FROM core_user WHERE id = %s", [u.pk])
            crudo = cur.fetchone()[0]
        self.assertNotIn("70.5", crudo)
        u.refresh_from_db()
        self.assertEqual(u.peso_inicial, 70.5)

    def test_url_de_video_peligrosa_rechazada(self):
        for url in ("javascript:alert(1)", "http://www.youtube.com/watch?v=abcdefghijk", "https://evil.example/video"):
            with self.assertRaises(ValidationError):
                Maquina(nombre="x", descripcion="y", video_url=url).full_clean()

    def test_embed_solo_con_id_valido(self):
        m = Maquina(nombre="x", descripcion="y", video_url="https://www.youtube.com/watch?v=abcdefghijk")
        self.assertEqual(m.embed_url, "https://www.youtube-nocookie.com/embed/abcdefghijk")
        m.video_url = "https://www.youtube.com/watch?v=<bad>"
        self.assertIsNone(m.embed_url)
