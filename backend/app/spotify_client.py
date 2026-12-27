"""Lectura de playlists públicas de Spotify (Client Credentials).

Con Client Credentials la app consulta con su propio permiso, sin que cada
persona inicie sesión en Spotify. Por eso no aplica el tope de 5 cuentas del
plan Personal: sirve para que cualquiera del grupo sume su música pegando el
link de una playlist pública.
"""
import re
import time

import httpx

from .config import settings

TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
MAX_CANCIONES = 200

_token: dict = {"valor": "", "vence": 0.0}

_ID = re.compile(r"(?:playlist[/:])([A-Za-z0-9]{22})")
_ID_SOLO = re.compile(r"^[A-Za-z0-9]{22}$")


class SinConfigurar(RuntimeError):
    pass


class ErrorSpotify(RuntimeError):
    """Mensaje apto para mostrar a la persona."""


def id_de_playlist(link: str) -> str:
    link = (link or "").strip()
    m = _ID.search(link)
    if m:
        return m.group(1)
    if _ID_SOLO.match(link):
        return link
    raise ErrorSpotify("Ese link no parece de una playlist de Spotify. Cópialo desde Compartir > Copiar enlace.")


def _token_app() -> str:
    if not settings.spotify_client_secret:
        raise SinConfigurar("Falta configurar SPOTIFY_CLIENT_SECRET en Vercel")
    if _token["valor"] and time.time() < _token["vence"]:
        return _token["valor"]
    try:
        r = httpx.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(settings.spotify_client_id, settings.spotify_client_secret),
            timeout=8.0,
        )
    except httpx.HTTPError as e:
        raise ErrorSpotify("No se pudo conectar con Spotify. Prueba en un rato.") from e
    if r.status_code != 200:
        raise ErrorSpotify("Spotify no aceptó las credenciales de la app. Revisa el Client Secret en Vercel.")
    t = r.json()
    _token["valor"] = t["access_token"]
    _token["vence"] = time.time() + t.get("expires_in", 3600) - 60
    return _token["valor"]


def _get(path: str, params: dict | None = None) -> httpx.Response:
    try:
        return httpx.get(
            f"{API}{path}", params=params, headers={"Authorization": f"Bearer {_token_app()}"}, timeout=10.0
        )
    except httpx.HTTPError as e:
        raise ErrorSpotify("No se pudo conectar con Spotify. Prueba en un rato.") from e


def _motivo(r: httpx.Response) -> str:
    try:
        return r.json().get("error", {}).get("message", "")
    except ValueError:
        return ""


def _pista(item: dict) -> dict | None:
    t = item.get("item") or item.get("track") or {}
    if not t or t.get("type", "track") != "track" or not t.get("name"):
        return None
    imagenes = (t.get("album") or {}).get("images") or []
    return {
        "titulo": t["name"],
        "artista": ", ".join(a.get("name", "") for a in t.get("artists") or [] if a.get("name")),
        "imagen": imagenes[-1]["url"] if imagenes else "",
    }


def leer_playlist(link: str) -> dict:
    """{"nombre", "canciones": [{titulo, artista, imagen}]} de una playlist pública."""
    pid = id_de_playlist(link)

    info = _get(f"/playlists/{pid}", {"fields": "name"})
    if info.status_code == 404:
        raise ErrorSpotify("No encontramos esa playlist. Revisa que sea pública.")
    if info.status_code in (401, 403):
        motivo = _motivo(info)
        raise ErrorSpotify(f"Spotify no deja leer esa playlist{f' ({motivo})' if motivo else ''}. Revisa que sea pública.")
    nombre = info.json().get("name", "") if info.status_code == 200 else ""

    canciones: list[dict] = []
    for ruta in (f"/playlists/{pid}/items", f"/playlists/{pid}/tracks"):
        offset = 0
        while len(canciones) < MAX_CANCIONES:
            r = _get(ruta, {"limit": 100, "offset": offset})
            if r.status_code != 200:
                break
            datos = r.json()
            items = datos.get("items") or []
            canciones += [p for p in (_pista(i) for i in items) if p]
            if not datos.get("next") or not items:
                break
            offset += len(items)
        if canciones:
            break
        if r.status_code in (401, 403):
            motivo = _motivo(r)
            raise ErrorSpotify(f"Spotify no deja leer esa playlist{f' ({motivo})' if motivo else ''}. Revisa que sea pública.")

    if not canciones and not nombre:
        raise ErrorSpotify("No encontramos esa playlist. Revisa que sea pública.")
    return {"nombre": nombre, "canciones": canciones[:MAX_CANCIONES]}
