from django.core.management.base import BaseCommand

from core.models import Ejercicio, Maquina, Rutina, RutinaEjercicio, User

MAQUINAS = [
    ("Prensa de piernas", "Siéntate con la espalda apoyada, pies al ancho de hombros y empuja sin bloquear las rodillas."),
    ("Jalón al pecho", "Agarra la barra más ancha que los hombros y llévala al pecho controlando la subida."),
    ("Press de pecho en máquina", "Ajusta el asiento para que las empuñaduras queden a la altura del pecho."),
    ("Cinta de correr", "Comienza caminando, engancha el cable de seguridad a tu ropa y aumenta la velocidad gradualmente."),
]


class Command(BaseCommand):
    help = "Crea datos de demostración (SOLO para desarrollo)."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="GymFlow#Demo2026")

    def handle(self, *args, **opts):
        pw = opts["password"]
        usuarios = [
            ("entrenador@gymflow.test", "Carla Entrenadora", User.Role.ENTRENADOR),
            ("cliente1@gymflow.test", "Diego Cliente", User.Role.GYMUSER),
            ("cliente2@gymflow.test", "Valentina Cliente", User.Role.GYMUSER),
            ("gimnasio@gymflow.test", "Gimnasio Central", User.Role.GYMESPACIO),
        ]
        creados = {}
        for email, nombre, rol in usuarios:
            u, nuevo = User.objects.get_or_create(email=email, defaults={"nombre": nombre, "role": rol})
            if nuevo:
                u.set_password(pw)
                if rol == User.Role.GYMUSER:
                    u.peso_inicial, u.altura = 70.0, 170.0
                u.save()
            creados[email] = u

        ejercicios = []
        for nombre, desc in MAQUINAS:
            m, _ = Maquina.objects.get_or_create(nombre=nombre, defaults={"descripcion": desc})
            e, _ = Ejercicio.objects.get_or_create(nombre=nombre, defaults={"maquina": m, "descripcion": desc[:300]})
            ejercicios.append(e)

        ent, cli = creados["entrenador@gymflow.test"], creados["cliente1@gymflow.test"]
        if not Rutina.objects.filter(cliente=cli).exists():
            r = Rutina.objects.create(entrenador=ent, cliente=cli, objetivo="Hipertrofia - semana 1")
            for i, e in enumerate(ejercicios[:3]):
                RutinaEjercicio.objects.create(rutina=r, ejercicio=e, series=3, repeticiones=12, orden=i)

        self.stdout.write(self.style.SUCCESS(f"Datos demo listos. Contraseña de las cuentas demo: {pw}"))
