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
    (("salsa", "tropical", "merengue", "bachata"), "Salsa"),
    (("cumbia",), "Cumbia"),
    (("regional mexicano", "norten", "banda", "ranchera", "mariachi", "grupera"), "Banda"),
    (("balada", "bolero", "romantic"), "Balada"),
    (("rock", "alternativ", "metal", "punk", "indie"), "Rock"),
    (("r&b", "soul", "funk"), "R&B"),
    (("hip-hop", "hip hop", "rap", "trap"), "Rap"),
    (("electr", "dance", "house", "techno"), "Electrónica"),
    (("pop",), "Pop"),
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def traducir_genero_itunes(nombre: str) -> str:
    n = _norm(nombre)
    if not n:
        return ""
    for claves, genero in _REGLAS:
        if any(k in n for k in claves):
            return genero
    return nombre.strip().title()


def _artistas_curados() -> dict[str, str]:
    mapa = {}
    for genero, pares in curated_data.SUGERENCIAS_POR_GENERO.items():
        for _, artista in pares:
            mapa.setdefault(_norm(artista), genero)
    for col in curated_data.COLECCIONES:
        for _, artista, genero in col["canciones"]:
            mapa.setdefault(_norm(artista), genero)
    return mapa


_CURADOS = _artistas_curados()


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
    if artista and _norm(artista) in _CURADOS:
        return {"genero": _CURADOS[_norm(artista)], "fuente": "catalogo"}
    if usar_internet and (titulo or artista):
        genero = _de_itunes(titulo, artista)
        if genero:
            return {"genero": genero, "fuente": "itunes"}
    return {"genero": OTROS, "fuente": "otros"}
