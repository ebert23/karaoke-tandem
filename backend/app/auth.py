"""Cuentas con Supabase Auth (Google o correo).

El navegador inicia sesión directo con Supabase y manda su token en
`Authorization: Bearer …`. Acá solo se valida ese token preguntándole a
Supabase quién es (GET /auth/v1/user), con un cache corto para no repetir la
consulta en cada request.

El token del request en curso queda en una ContextVar (la pone el middleware
de main.py) y se valida recién cuando algo lo necesita, por ejemplo una
acción de admin. Así los requests comunes no pagan la consulta a Supabase.
"""
import hashlib
import time
from contextvars import ContextVar

import httpx

from .config import settings

_token_actual: ContextVar[str] = ContextVar("token_actual", default="")
_cache: dict[str, tuple[float, dict | None]] = {}
CACHE_SEG = 300


class NoAutenticado(Exception):
    pass


def disponible() -> bool:
    return bool(settings.supabase_url and settings.supabase_anon_key)


def fijar_token(authorization: str) -> object:
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return _token_actual.set(token)


def soltar_token(marca) -> None:
    _token_actual.reset(marca)


def nombre_de(meta: dict) -> str:
    """El nombre visible que manda el proveedor (Google, Spotify...)."""
    for clave in ("full_name", "name", "preferred_username", "user_name", "nickname"):
        valor = meta.get(clave)
        if isinstance(valor, str) and valor.strip():
            return " ".join(valor.split())[:40]
    return ""


def _validar(token: str) -> dict | None:
    clave = hashlib.sha256(token.encode()).hexdigest()
    ahora = time.time()
    en_cache = _cache.get(clave)
    if en_cache and en_cache[0] > ahora:
        return en_cache[1]
    try:
        r = httpx.get(
            f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
            headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {token}"},
            timeout=6.0,
        )
    except httpx.HTTPError:
        return None  # sin cache: el próximo intento vuelve a preguntar
    usuario = None
    if r.status_code == 200:
        d = r.json()
        meta = d.get("user_metadata") or {}
        # Spotify (y otros) pueden no traer email: todo funciona con "" y
        # el nombre sale de lo que el proveedor sí manda.
        usuario = {
            "uid": d.get("id", ""),
            "email": d.get("email") or "",
            "nombre": nombre_de(meta),
        }
        if not usuario["uid"]:
            usuario = None
    if len(_cache) > 2000:
        _cache.clear()
    _cache[clave] = (ahora + CACHE_SEG, usuario)
    return usuario


def cuenta_actual() -> dict | None:
    """{uid, email, nombre} de quien hace el request, o None si no inició sesión."""
    token = _token_actual.get()
    if not token or not disponible():
        return None
    return _validar(token)


def uid_actual() -> str:
    c = cuenta_actual()
    return c["uid"] if c else ""
