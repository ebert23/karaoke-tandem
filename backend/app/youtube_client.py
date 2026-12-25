"""Cliente mínimo de YouTube Data API v3 (solo búsqueda de video)."""
import re

import httpx

from .config import settings

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"

# Lo que delata una versión para cantar: "Karaoke", "Pista", "Instrumental con
# letra". Una canción original no lleva ninguna de estas palabras en el título.
_ES_KARAOKE = re.compile(r"karaoke|\bpista\b|instrumental\s+con\s+letra|sing\s*along", re.IGNORECASE)


class ErrorYoutube(RuntimeError):
    """Falló la consulta a YouTube. El mensaje es apto para mostrar: nunca
    lleva la URL de la consulta (que incluye la API key)."""


def disponible() -> bool:
    return bool(settings.youtube_api_key)


def consulta_karaoke(q: str) -> str:
    """Le agrega "karaoke" a la búsqueda si la persona no lo escribió."""
    q = " ".join(q.split())
    return q if re.search(r"karaoke", q, re.IGNORECASE) else f"{q} karaoke"


def es_karaoke(titulo: str) -> bool:
    return bool(_ES_KARAOKE.search(titulo or ""))


def buscar(q: str, max_resultados: int = 8) -> list[dict]:
    """Solo versiones karaoke: se busca con "karaoke" agregado y se descartan
    los videos cuyo título no lo dice (videoclips, en vivo, covers)."""
    if not settings.youtube_api_key:
        raise RuntimeError("YOUTUBE_API_KEY no configurada")

    try:
        resp = httpx.get(
            SEARCH_URL,
            params={
                "part": "snippet",
                "q": consulta_karaoke(q),
                "type": "video",
                "videoCategoryId": "10",  # Música
                "videoEmbeddable": "true",  # que se pueda reproducir dentro de la app
                # Se piden de más porque después se filtran los que no son karaoke.
                "maxResults": 20,
                "key": settings.youtube_api_key,
            },
            timeout=8.0,
        )
        resp.raise_for_status()
    except httpx.HTTPError as e:
        # El texto de un error de httpx trae la URL completa, con la key: no
        # se lo pasamos a nadie.
        raise ErrorYoutube("No se pudo consultar YouTube en este momento") from e
    data = resp.json()

    resultados = []
    for item in data.get("items", []):
        video_id = item.get("id", {}).get("videoId")
        snippet = item.get("snippet", {})
        titulo = snippet.get("title", "")
        if not video_id or not es_karaoke(titulo):
            continue
        resultados.append({
            "titulo": titulo,
            "canal": snippet.get("channelTitle", ""),
            "link_youtube": f"https://youtu.be/{video_id}",
            "miniatura": snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
        })
        if len(resultados) >= max_resultados:
            break
    return resultados
