"""Género automático para una canción, a partir del título y el artista.

Se prueba en este orden y se queda con la primera respuesta:
  1. el mismo artista ya está en la lista del grupo → su género de siempre;
  2. el artista está en los datos curados de la app (sugerencias y colecciones);
  3. iTunes Search API (gratis, sin key), con su género traducido a los de la
     app. Solo viajan el título y el artista de la canción.
  4. "Otros".

Es una sugerencia: el formulario la muestra y la persona la puede cambiar.
"""
import unicodedata
from collections import Counter

import httpx

from . import curated_data, db

ITUNES_URL = "https://itunes.apple.com/search"
OTROS = "Otros"

# Palabras del género de iTunes → género de la app. El orden importa: "pop
# latino urbano" tiene que caer en Reggaetón antes que en Pop.
_REGLAS = [
    (("urbano", "reggaet", "dembow"), "Reggaetón"),
    (("salsa", "tropical"), "Salsa"),
    (("cumbia",), "Cumbia"),
    (("regional mexicano", "norten", "banda", "ranchera", "mariachi", "grupera", "corrido"), "Banda"),
    (("balada", "bolero", "romantic"), "Balada"),
    (("rock", "alternativ", "metal", "punk", "indie", "grunge"), "Rock"),
    (("r&b", "soul", "funk"), "R&B"),
    (("hip-hop", "hip hop", "rap", "trap"), "Rap"),
    (("electr", "dance", "house", "techno"), "Electrónica"),
    (("pop",), "Pop"),
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


# Géneros de iTunes que no dicen nada de la canción ("Músicas del mundo",
# "Latina"): mejor "Otros" para que la persona lo cambie si quiere.
_GENERICOS = {"musicas del mundo", "musica del mundo", "world", "worldwide", "latina", "latin", "latino", "musica", "music", "vocal"}


def traducir_genero_itunes(nombre: str) -> str:
    n = _norm(nombre)
    if not n or n in _GENERICOS:
        return ""
    for claves, genero in _REGLAS:
        if any(k in n for k in claves):
            return genero
    return nombre.strip().title()


def _catalogo_curado() -> tuple[dict[tuple[str, str], str], dict[str, str]]:
    """(canción → género, artista → género más común) de las colecciones,
    que le ponen género a cada canción. Las sugerencias por género solo se
    usan para artistas que no aparecen en ninguna colección."""
    por_cancion: dict[tuple[str, str], str] = {}
    por_artista: dict[str, Counter] = {}
    for col in curated_data.COLECCIONES:
        for titulo, artista, genero in col["canciones"]:
            g = traducir_genero_itunes(genero)
            por_cancion.setdefault((_norm(titulo), _norm(artista)), g)
            por_artista.setdefault(_norm(artista), Counter())[g] += 1
    artistas = {a: c.most_common(1)[0][0] for a, c in por_artista.items()}
    for genero, pares in curated_data.SUGERENCIAS_POR_GENERO.items():
        for _, artista in pares:
            artistas.setdefault(_norm(artista), traducir_genero_itunes(genero))
    return por_cancion, artistas


_CURADO_CANCION, _CURADO_ARTISTA = _catalogo_curado()


def _del_grupo(id_grupo: str, artista: str) -> str:
    filas = db.fetch_all("SELECT artista, genero FROM canciones WHERE id_grupo = %s", (id_grupo,))
    clave = _norm(artista)
    generos = Counter(f["genero"] for f in filas if _norm(f["artista"]) == clave and (f["genero"] or "").strip())
    return generos.most_common(1)[0][0] if generos else ""


def _de_itunes(titulo: str, artista: str) -> str:
    try:
        resp = httpx.get(
            ITUNES_URL,
            params={"term": f"{titulo} {artista}".strip(), "entity": "song", "limit": 5, "country": "PE"},
            timeout=3.0,
        )
        resp.raise_for_status()
        resultados = resp.json().get("results", [])
    except (httpx.HTTPError, ValueError):
        return ""
    # Primero el que coincide con el artista; si ninguno, el primero.
    clave = _norm(artista)
    for r in resultados:
        if clave and clave in _norm(r.get("artistName", "")):
            return traducir_genero_itunes(r.get("primaryGenreName", ""))
    return traducir_genero_itunes(resultados[0].get("primaryGenreName", "")) if resultados else ""


def adivinar(titulo: str, artista: str, id_grupo: str | None = None, usar_internet: bool = True) -> dict:
    """{"genero": ..., "fuente": "grupo" | "catalogo" | "itunes" | "otros"}"""
    titulo, artista = (titulo or "").strip(), (artista or "").strip()
    if id_grupo and artista:
        genero = _del_grupo(id_grupo, artista)
        if genero:
            return {"genero": genero, "fuente": "grupo"}
    clave = (_norm(titulo), _norm(artista))
    if clave in _CURADO_CANCION:
        return {"genero": _CURADO_CANCION[clave], "fuente": "catalogo"}
    if artista and _norm(artista) in _CURADO_ARTISTA:
        return {"genero": _CURADO_ARTISTA[_norm(artista)], "fuente": "catalogo"}
    if usar_internet and (titulo or artista):
        genero = _de_itunes(titulo, artista)
        if genero:
            return {"genero": genero, "fuente": "itunes"}
    return {"genero": OTROS, "fuente": "otros"}
