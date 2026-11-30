import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from . import ia
from .chatbot import MAX_LARGO, SUGERENCIAS, responder


@login_required
def chat(request):
    return render(request, "chat.html", {"sugerencias": SUGERENCIAS})


@login_required
@require_POST
def chat_enviar(request):
    try:
        datos = json.loads(request.body[:2000].decode("utf-8"))
        texto = datos.get("mensaje", "") if isinstance(datos, dict) else ""
        if not isinstance(texto, str):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Solicitud inválida."}, status=400)
    texto = texto[:MAX_LARGO]
    return JsonResponse(ia.responder_ia(texto, request.user) or responder(texto, request.user))
