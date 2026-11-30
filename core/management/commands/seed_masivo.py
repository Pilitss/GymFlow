import random
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import (Ejercicio, Maquina, Notificacion, RegistroProgreso, Rutina, RutinaEjercicio,
                         Suscripcion, User)

NOMBRES = ["Sofía", "Mateo", "Valentina", "Benjamín", "Camila", "Joaquín", "Fernanda", "Vicente", "Javiera", "Martín",
           "Constanza", "Agustín", "Catalina", "Tomás", "Isidora", "Felipe", "Antonia", "Nicolás", "Francisca", "Diego",
           "Macarena", "Sebastián", "Daniela", "Cristóbal", "Paula", "Ignacio", "Carolina", "Matías", "Florencia", "Gabriel"]
APELLIDOS = ["González", "Muñoz", "Rojas", "Díaz", "Pérez", "Soto", "Contreras", "Silva", "Martínez", "Sepúlveda",
             "Morales", "Rodríguez", "López", "Fuentes", "Hernández", "Torres", "Araya", "Flores", "Espinoza", "Valenzuela",
             "Castillo", "Tapia", "Reyes", "Gutiérrez", "Castro", "Pizarro", "Álvarez", "Vásquez", "Sanhueza", "Carrasco"]
MAQUINAS = [
    ("Prensa de piernas", "Siéntate con la espalda apoyada y empuja la plataforma sin bloquear las rodillas."),
    ("Jalón al pecho", "Agarra la barra más ancha que los hombros y llévala al pecho controlando la subida."),
    ("Press de pecho en máquina", "Ajusta el asiento para que las empuñaduras queden a la altura del pecho."),
    ("Cinta de correr", "Comienza caminando, engancha el cable de seguridad y aumenta la velocidad gradualmente."),
    ("Bicicleta estática", "Ajusta la altura del asiento para que la rodilla quede levemente flexionada al pedalear."),
    ("Remo sentado", "Mantén la espalda recta y lleva las manillas hacia el abdomen juntando los omóplatos."),
    ("Press de hombros", "Empuja las empuñaduras hacia arriba sin arquear la zona lumbar."),
    ("Curl de piernas", "Flexiona las rodillas llevando los talones hacia los glúteos de forma controlada."),
    ("Extensión de piernas", "Extiende las rodillas sin bloquearlas y baja lentamente."),
    ("Elíptica", "Pedalea de forma fluida con la espalda erguida y los hombros relajados."),
    ("Polea alta", "Tira de la polea hacia abajo con el pecho abierto y el core activo."),
    ("Abductor", "Abre las piernas contra la resistencia y vuelve despacio a la posición inicial."),
    ("Aductor", "Cierra las piernas con control sin impulsarte con el torso."),
    ("Mariposa (pec deck)", "Junta los brazos al frente manteniendo los codos levemente flexionados."),
    ("Máquina Smith", "Usa la barra guiada para sentadillas o press con la espalda neutra."),
    ("Hack squat", "Apoya la espalda y baja hasta 90° de rodilla empujando con los talones."),
]
OBJETIVOS = ["Hipertrofia", "Pérdida de grasa", "Resistencia", "Fuerza", "Tonificación", "Movilidad", "Acondicionamiento"]
NOTAS = ["", "", "Buena sesión", "Subí el peso", "Me costó la última serie", "Con buena técnica", "Un poco cansado", "Sin molestias"]


class Command(BaseCommand):
    help = "Genera datos FALSOS masivos para la demo (≥1000 registros). Idempotente: no duplica usuarios demo."

    def add_arguments(self, parser):
        parser.add_argument("--clientes", type=int, default=150)
        parser.add_argument("--entrenadores", type=int, default=8)
        parser.add_argument("--gimnasios", type=int, default=5)
        parser.add_argument("--registros", type=int, default=1200, help="registros de progreso a crear")
        parser.add_argument("--password", default="GymFlow#Demo2026")

    def handle(self, *a, **o):
        rnd = random.Random(2026)
        pw = make_password(o["password"])  # un solo hash PBKDF2 compartido: mucho más rápido
        existentes = set(User.objects.values_list("email", flat=True))

        def crear_usuarios(rol, n, prefijo):
            nuevos = []
            for i in range(1, n + 1):
                email = f"{prefijo}{i}@demo.gymflow.test"
                if email in existentes:
                    continue
                u = User(email=email, nombre=f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)}", role=rol,
                         password=pw, is_active=True)
                if rol == User.Role.GYMUSER:
                    u.peso_inicial = round(rnd.uniform(52, 105), 1)
                    u.altura = float(rnd.randint(150, 195))
                elif rol == User.Role.ENTRENADOR:
                    u.especialidad = rnd.choice(["Fuerza", "Funcional", "Cardio", "Rehabilitación"])
                nuevos.append(u)
            User.objects.bulk_create(nuevos)
            return len(nuevos)

        n_ent = crear_usuarios(User.Role.ENTRENADOR, o["entrenadores"], "entrenador")
        n_cli = crear_usuarios(User.Role.GYMUSER, o["clientes"], "cliente")
        n_gym = crear_usuarios(User.Role.GYMESPACIO, o["gimnasios"], "gimnasio")

        for nombre, desc in MAQUINAS:
            m, _ = Maquina.objects.get_or_create(nombre=nombre, defaults={"descripcion": desc})
            Ejercicio.objects.get_or_create(nombre=nombre, defaults={"maquina": m, "descripcion": desc[:300]})
        ejercicios = list(Ejercicio.objects.all())

        entrenadores = list(User.objects.filter(email__endswith="@demo.gymflow.test", role=User.Role.ENTRENADOR))
        clientes = list(User.objects.filter(email__endswith="@demo.gymflow.test", role=User.Role.GYMUSER))
        gimnasios = list(User.objects.filter(email__endswith="@demo.gymflow.test", role=User.Role.GYMESPACIO))

        # Rutinas (solo si todavía no hay rutinas demo) con 3 a 5 ejercicios cada una
        n_rut = n_items = 0
        if entrenadores and clientes and not Rutina.objects.filter(cliente__in=clientes).exists():
            hoy = timezone.localdate()
            rutinas = [Rutina(entrenador=rnd.choice(entrenadores), cliente=c,
                              objetivo=f"{rnd.choice(OBJETIVOS)} - semana {rnd.randint(1, 8)}",
                              fecha=hoy - timedelta(days=rnd.randint(0, 60)), activa=rnd.random() < 0.85)
                       for c in clientes for _ in range(rnd.choice([1, 2]))]
            Rutina.objects.bulk_create(rutinas)
            rutinas = list(Rutina.objects.filter(cliente__in=clientes))
            items = []
            for r in rutinas:
                for i, e in enumerate(rnd.sample(ejercicios, k=rnd.randint(3, 5))):
                    items.append(RutinaEjercicio(rutina=r, ejercicio=e, series=rnd.randint(2, 5),
                                                 repeticiones=rnd.choice([8, 10, 12, 15]), orden=i))
            RutinaEjercicio.objects.bulk_create(items)
            n_rut, n_items = len(rutinas), len(items)
            Notificacion.objects.bulk_create(
                [Notificacion(usuario=r.cliente, mensaje=f"Nueva rutina asignada: {r.objetivo}"[:200], leida=rnd.random() < 0.6)
                 for r in rutinas])

        # Registros de progreso
        n_reg = 0
        if o["registros"] > 0 and not RegistroProgreso.objects.filter(cliente__in=clientes).exists():
            its = list(RutinaEjercicio.objects.filter(rutina__cliente__in=clientes, rutina__activa=True)
                       .select_related("rutina"))
            ahora = timezone.now()
            regs = []
            for _ in range(o["registros"] if its else 0):
                it = rnd.choice(its)
                regs.append(RegistroProgreso(
                    cliente_id=it.rutina.cliente_id, item=it, fecha=ahora - timedelta(days=rnd.randint(0, 90), hours=rnd.randint(0, 12)),
                    series_realizadas=rnd.randint(1, it.series), repeticiones_realizadas=rnd.randint(max(1, it.repeticiones - 3), it.repeticiones + 2),
                    peso_corporal=round(rnd.uniform(52, 105), 1), notas=rnd.choice(NOTAS)))
            RegistroProgreso.objects.bulk_create(regs, batch_size=500)
            n_reg = len(regs)

        # Suscripciones Pro
        n_sus = 0
        for g in gimnasios:
            if not g.suscripciones.exists():
                s = Suscripcion.objects.create(gimnasio=g)
                if rnd.random() < 0.7:
                    s.registrar_pago()
                n_sus += 1

        total = n_ent + n_cli + n_gym + n_rut + n_items + n_reg + n_sus
        self.stdout.write(self.style.SUCCESS(
            f"Listo. Nuevos: {n_ent} entrenadores, {n_cli} clientes, {n_gym} gimnasios, {n_rut} rutinas, "
            f"{n_items} ejercicios de rutina, {n_reg} registros de progreso, {n_sus} suscripciones "
            f"(total nuevos: {total}). Contraseña demo: {o['password']}"))
