import re
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError

HOSTS_PERMITIDOS = {
    "www.youtube.com", "youtube.com", "m.youtube.com", "youtu.be",
    "www.youtube-nocookie.com", "vimeo.com", "player.vimeo.com",
}
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def validar_url_video(value):
    """Solo https y solo plataformas de video conocidas (evita javascript:, data: y sitios arbitrarios)."""
    u = urlparse(value)
    if u.scheme != "https" or (u.hostname or "").lower() not in HOSTS_PERMITIDOS:
        raise ValidationError("La URL debe ser https y de YouTube o Vimeo.")


def url_embebida(value):
    """Convierte un enlace de YouTube en URL de embed (privacy-enhanced). None si no aplica."""
    if not value:
        return None
    u = urlparse(value)
    host = (u.hostname or "").lower()
    vid = None
    if host in ("www.youtube.com", "youtube.com", "m.youtube.com") and u.path == "/watch":
        vid = (parse_qs(u.query).get("v") or [None])[0]
    elif host == "youtu.be":
        vid = u.path.lstrip("/")
    if vid and _YT_ID.match(vid):
        return f"https://www.youtube-nocookie.com/embed/{vid}"
    return None
