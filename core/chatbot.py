"""FlowBot: asistente de GymFlow basado en reglas.

- No usa servicios externos ni claves (sin riesgo de fuga de datos personales).
- No guarda las conversaciones (privacidad por diseño).
- Solo consulta datos que el propio usuario ya puede ver en la aplicación.
"""
import re
import unicodedata

MAX_LARGO = 300

SUGERENCIAS = ["¿Cómo calentar?", "Ver máquinas", "Mis rutinas", "Calcular IMC", "¿Cuánto descansar?"]


def _norm(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _tiene(t, *claves):
    return any(c in t for c in claves)


def _resp(texto, enlaces=None, sugerencias=None):
    return {"respuesta": texto, "enlaces": enlaces or [], "sugerencias": sugerencias or SUGERENCIAS[:3]}


def _buscar_maquina(t):
    from django.urls import reverse
    from .models import Maquina

    palabras = set(re.findall(r"[a-z0-9]+", t))
    for m in Maquina.objects.all()[:200]:
        claves = [p for p in re.findall(r"[a-z0-9]+", _norm(m.nombre)) if len(p) >= 4]
        if claves and all(p in palabras for p in claves) or (claves and _norm(m.nombre) in t):
            desc = m.descripcion.strip().replace("\n", " ")
            if len(desc) > 220:
                desc = desc[:220].rsplit(" ", 1)[0] + "…"
            return _resp(
                f"{m.nombre}: {desc}",
                [{"texto": f"Ver tutorial de {m.nombre}", "url": reverse("maquina_detalle", args=[m.pk])}],
                ["Ver máquinas", "¿Cómo calentar?"],
            )
    return None


def _imc(t):
    nums = [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", t)]
    peso = next((n for n in nums if 30 <= n <= 250), None)
    alt = next((n for n in nums if 1.0 <= n <= 2.5 or 100 <= n <= 250 and n != peso), None)
    if peso is None or alt is None:
        return _resp(
            "Para calcular tu IMC escríbeme tu peso y altura, por ejemplo: «IMC peso 70 altura 175».",
            sugerencias=["IMC peso 70 altura 175", "Ver máquinas"],
        )
    alt_m = alt / 100 if alt > 3 else alt
    imc = peso / (alt_m ** 2)
    if imc < 18.5:
        cat = "bajo peso"
    elif imc < 25:
        cat = "rango normal"
    elif imc < 30:
        cat = "sobrepeso"
    else:
        cat = "obesidad"
    return _resp(
        f"Tu IMC es {imc:.1f} ({cat}). Es solo una referencia general: no distingue masa muscular. "
        "Consulta a un profesional de la salud para una evaluación completa.",
        sugerencias=["¿Cómo calentar?", "Mis rutinas"],
    )


def _mis_rutinas(user):
    from django.urls import reverse

    role = getattr(user, "role", "")
    if role == "GYMUSER":
        rutinas = list(user.rutinas.filter(activa=True).select_related("entrenador")[:5])
        if not rutinas:
            return _resp("Aún no tienes rutinas activas. Tu entrenador te asignará una y te avisaremos.")
        return _resp(
            "Estas son tus rutinas activas:",
            [{"texto": f"{r.objetivo} · {r.entrenador.nombre}", "url": reverse("rutina_detalle", args=[r.pk])} for r in rutinas],
            ["Ver máquinas", "¿Cómo registrar progreso?"],
        )
    if role == "ENTRENADOR":
        return _resp(
            "Puedes crear y asignar rutinas desde «Nueva rutina», y revisar el avance de tus clientes en «Clientes».",
            [{"texto": "Nueva rutina", "url": reverse("rutina_crear")}, {"texto": "Mis clientes", "url": reverse("clientes")}],
        )
    return _resp("Las rutinas las gestionan entrenadores y GymUsers. Tu rol no usa esa sección.")


def responder(texto, user):
    texto = (texto or "").strip()[:MAX_LARGO]
    if not texto:
        return _resp("Escríbeme tu pregunta y te ayudo.")
    t = _norm(texto)

    if _tiene(t, "imc", "indice de masa"):
        return _imc(t)
    if _tiene(t, "hola", "buenas", "buenos dias", "buenas tardes", "hey") and len(t) < 25:
        nombre = getattr(user, "nombre", "") or ""
        return _resp(f"¡Hola {nombre}! Soy FlowBot, tu asistente de entrenamiento. ¿En qué te ayudo?")
    if _tiene(t, "gracias", "genial", "perfecto"):
        return _resp("¡De nada! Si tienes otra duda, aquí estoy. 💪")

    if _tiene(t, "mis rutinas", "rutina", "plan de entrenamiento"):
        return _mis_rutinas(user)
    if _tiene(t, "progreso", "bitacora", "registrar"):
        from django.urls import reverse
        if getattr(user, "role", "") == "ENTRENADOR":
            return _resp("Puedes revisar el progreso de cada cliente desde la sección Clientes.",
                         [{"texto": "Mis clientes", "url": reverse("clientes")}])
        return _resp(
            "Entra a una de tus rutinas y pulsa «Registrar» en el ejercicio que hiciste: anota series, repeticiones y peso. "
            "Todo queda en tu bitácora y tu entrenador puede verlo.",
            [{"texto": "Mi bitácora", "url": reverse("bitacora")}] if getattr(user, "role", "") == "GYMUSER" else [],
        )

    if _tiene(t, "calentar", "calentamiento", "entrada en calor"):
        return _resp("Haz 5–10 minutos de cardio suave (caminata o bicicleta), movilidad de articulaciones y 1–2 series ligeras del primer ejercicio antes de subir el peso.",
                     sugerencias=["¿Cuánto descansar?", "Evitar lesiones"])
    if _tiene(t, "descans", "pausa entre", "recuper"):
        return _resp("Entre series descansa 60–90 s para hipertrofia, 2–3 min para fuerza y 30–45 s para resistencia. Entre sesiones del mismo músculo, deja 48 horas. Dormir 7–9 horas ayuda mucho.",
                     sugerencias=["¿Cómo calentar?", "Hidratación"])
    if _tiene(t, "lesion", "dolor", "lesionar", "duele"):
        return _resp("Prioriza la técnica sobre el peso y detente si sientes dolor agudo (no confundir con la fatiga muscular). Si el dolor persiste, consulta a un profesional de la salud.",
                     sugerencias=["¿Cómo calentar?", "Ver máquinas"])
    if _tiene(t, "agua", "hidrata", "beber"):
        return _resp("Toma agua antes, durante y después de entrenar; unos 150–250 ml cada 15–20 minutos de ejercicio es una buena referencia.")
    if _tiene(t, "proteina", "comer", "dieta", "nutricion", "alimenta"):
        return _resp("Como guía general: prioriza comida real, proteínas en cada comida, hidratos alrededor del entrenamiento e hidratación. "
                     "Para un plan personalizado consulta a un nutricionista.")
    if _tiene(t, "principiante", "empezar", "comenzar", "novato"):
        return _resp("Empieza con 2–3 sesiones semanales, rutinas de cuerpo completo, pesos moderados y mucha atención a la técnica. Mira el tutorial de cada máquina antes de usarla.",
                     sugerencias=["Ver máquinas", "¿Cómo calentar?"])
    if _tiene(t, "version pro", "gymespacio", "suscripcion", "membresia", "pago"):
        from django.urls import reverse
        return _resp("La Versión Pro es para gimnasios (rol GymEspacio): se registra, se realiza el pago (simulado en este prototipo) y se verifica la membresía.",
                     [{"texto": "Versión Pro", "url": reverse("pro")}] if getattr(user, "role", "") == "GYMESPACIO" else [])
    if _tiene(t, "dato", "privacidad", "seguridad", "cifrad"):
        return _resp("Tu peso y altura se guardan cifrados, el acceso se controla por rol y esta conversación no se almacena.")

    if _tiene(t, "maquina", "tutorial", "video", "equipo", "aparato"):
        from django.urls import reverse
        from .models import Maquina
        ms = list(Maquina.objects.all()[:5])
        enlaces = [{"texto": m.nombre, "url": reverse("maquina_detalle", args=[m.pk])} for m in ms]
        enlaces.append({"texto": "Ver todas las máquinas", "url": reverse("maquinas")})
        return _resp("Tenemos tutoriales en video de cada máquina. Algunas:", enlaces, ["¿Cómo calentar?", "Mis rutinas"])

    r = _buscar_maquina(t)
    if r:
        return r

    return _resp("No estoy seguro de haber entendido. Puedo ayudarte con máquinas, rutinas, calentamiento, descanso, hidratación, lesiones, IMC y el uso de GymFlow.",
                 sugerencias=SUGERENCIAS)
