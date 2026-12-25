"""Lógica de negocio de Retos: aleatorio por categoría, altas y bajas."""
import random
import re
import unicodedata

from .. import db
from .. import retos_especiales as especiales
from ..curated_data import DEFAULT_RETOS
from . import grupos as grupos_svc
from .ids import new_id

CATEGORIAS = ["Normal", "Picante", "Creativo", "Grupo", "Shots"]

# Lo que el modo familiar saca de la baraja: lo picante y lo que lleva trago.
CATEGORIAS_ADULTAS = {"picante", "shots"}


class RetoDuplicado(ValueError):
    """Subclase para que el router responda 400 y no la confunda con el otro
    ValueError de estas rutas ("Reto no encontrado", que es 404)."""


class RetoNoPermitido(ValueError):
    """Un reto Picante o Shots en un grupo con modo familiar (el router lo
    responde 400, igual que el duplicado)."""


def _clave(texto: str) -> str:
    """Forma normalizada del texto, para comparar retos repetidos.

    Sin mayúsculas, tildes ni puntuación: escribir el mismo reto dos veces con
    una coma de diferencia es lo que pasa en la práctica, y tener el duplicado
    en la baraja hace que salga el doble de seguido que los demás.
    """
    s = unicodedata.normalize("NFKD", (texto or "").strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def seed_default_retos(id_grupo: str) -> None:
    """Carga los retos por defecto para un grupo recién creado (un solo request)."""
    filas = [(new_id("R"), id_grupo, texto, dificultad, categoria) for texto, dificultad, categoria in DEFAULT_RETOS]
    db.execute_many(
        "INSERT INTO retos (id, id_grupo, texto, dificultad, categoria) VALUES (%s, %s, %s, %s, %s)",
        filas,
    )


def _row_to_out(row: dict) -> dict:
    return {
        "id": row["id"],
        "texto": row["texto"],
        "dificultad": row["dificultad"],
        "categoria": row["categoria"],
    }


def es_familiar(id_grupo: str) -> bool:
    grupo = grupos_svc.get_por_id(id_grupo)
    return bool(grupo and grupo.get("modo_familiar"))


def listar(
    id_grupo: str,
    categoria: str | None = None,
    respetar_modo_familiar: bool = True,
    incluir_especiales: bool = True,
) -> list[dict]:
    """Retos del grupo, más los de fechas especiales que valen hoy (temporada
    y cumpleaños, ver retos_especiales.py).

    En modo familiar no salen los Picante ni los Shots. Los chequeos internos
    (duplicados, restaurar) pasan respetar_modo_familiar=False e
    incluir_especiales=False porque necesitan la baraja propia completa.
    `categoria="Especial"` devuelve solo los de fechas especiales.
    """
    rows = [_row_to_out(r) for r in db.fetch_all("SELECT * FROM retos WHERE id_grupo = %s", (id_grupo,))]
    grupo = None
    if incluir_especiales or respetar_modo_familiar:
        grupo = grupos_svc.get_por_id(id_grupo)
    if incluir_especiales:
        rows += especiales.especiales_de_hoy(grupo)
    if respetar_modo_familiar and grupo and grupo.get("modo_familiar"):
        rows = [r for r in rows if r["categoria"].lower() not in CATEGORIAS_ADULTAS]
    if categoria and categoria.lower() == "especial":
        rows = [r for r in rows if r.get("especial")]
    elif categoria:
        rows = [r for r in rows if r["categoria"].lower() == categoria.lower()]
    return rows


# Mientras haya retos de fecha especial, uno de cada dos sorteos sale de ahí:
# son pocos al lado de la baraja completa y, sin este empujón, en una noche
# de Navidad casi no aparecerían.
PROB_ESPECIAL = 0.5


def aleatorio(id_grupo: str, categoria: str | None = None, excluir: str = "") -> dict:
    """Un reto al azar. `excluir` es el que se está mostrando ahora.

    Sin eso, apretar "Otro reto" en una categoría chica devolvía el mismo una
    y otra vez: random.choice no tiene memoria. Si el único candidato es
    justamente el excluido se devuelve igual — mejor repetir que quedarse sin
    reto.
    """
    disponibles = listar(id_grupo, categoria)
    if not disponibles:
        raise ValueError("No hay retos disponibles para esa categoría")
    otros = [r for r in disponibles if r["id"] != excluir] or disponibles
    especiales_hoy = [r for r in otros if r.get("especial")]
    if especiales_hoy and len(especiales_hoy) < len(otros) and random.random() < PROB_ESPECIAL:
        return random.choice(especiales_hoy)
    return random.choice(otros)


def set_cumpleanero(id_grupo: str, id_usuario_actor: str, nombre: str) -> dict:
    """Anota quién cumple años hoy (vacío = se terminó el festejo).

    Lo puede hacer cualquier miembro del grupo: es para celebrar, no borra ni
    cambia nada de nadie, y al día siguiente se apaga solo.
    """
    grupo = grupos_svc.get_por_id(id_grupo)
    if grupo is None:
        raise ValueError("Grupo no encontrado")
    if grupos_svc.usuarios_svc.get_por_id(id_grupo, id_usuario_actor) is None:
        raise PermissionError("Solo alguien del grupo puede anotar un cumpleaños")
    nombre = " ".join((nombre or "").split())[:40]
    fecha = especiales.hoy_lima().isoformat() if nombre else ""
    try:
        db.execute(
            "UPDATE grupos SET cumpleanero = %s, cumpleanero_fecha = %s WHERE id = %s",
            (nombre, fecha, id_grupo),
        )
    except Exception as e:  # columna que falta: la base no corrió la migración
        if "cumpleanero" in str(e):
            raise grupos_svc.FaltaMigracion(
                "Falta preparar la base para los cumpleaños: corre scripts/migrate_retos_especiales.py"
            ) from e
        raise
    return estado_especiales(id_grupo)


def estado_especiales(id_grupo: str) -> dict:
    """Lo que la pantalla de retos necesita para mostrar la fecha especial."""
    grupo = grupos_svc.get_por_id(id_grupo)
    temporada = especiales.temporada_activa()
    return {
        "temporada": (
            {"id": temporada["id"], "etiqueta": temporada["etiqueta"], "hasta": temporada["hasta"]} if temporada else None
        ),
        "cumpleanero": especiales.cumpleanero_de_hoy(grupo),
    }


def crear(id_grupo: str, texto: str, dificultad: str, categoria: str) -> dict:
    texto = texto.strip()
    if categoria.lower() in CATEGORIAS_ADULTAS and es_familiar(id_grupo):
        raise RetoNoPermitido("El grupo está en modo familiar: no se pueden agregar retos Picante ni Shots")
    clave = _clave(texto)
    for existente in listar(id_grupo, respetar_modo_familiar=False, incluir_especiales=False):
        if _clave(existente["texto"]) == clave:
            raise RetoDuplicado(f'Ese reto ya está en la baraja: "{existente["texto"]}"')

    id_reto = new_id("R")
    db.execute(
        "INSERT INTO retos (id, id_grupo, texto, dificultad, categoria) VALUES (%s, %s, %s, %s, %s)",
        (id_reto, id_grupo, texto, dificultad, categoria),
    )
    return {"id": id_reto, "texto": texto, "dificultad": dificultad, "categoria": categoria}


def restaurar_defaults(id_grupo: str, id_usuario_actor: str) -> int:
    """Agrega los retos por defecto que le falten al grupo. Devuelve cuántos.

    Hace falta porque seed_default_retos solo corre al crear el grupo: cuando
    la baraja por defecto crece (o cuando alguien borró algo y se arrepintió),
    los grupos que ya existían no se enteran nunca.

    Es a pedido y no automático — la categoría Shots no le sirve a todas las
    salas, y meterle retos de alcohol a un grupo de la oficina sin que nadie lo
    haya pedido sería peor que no tenerlos. Solo agrega: nunca borra ni pisa
    los retos propios del grupo.
    """
    grupo = grupos_svc.get_por_id(id_grupo)
    if grupo is None:
        raise ValueError("Grupo no encontrado")
    if not grupos_svc.es_admin(grupo, id_usuario_actor):
        raise PermissionError("Solo un admin del grupo puede traer los retos que faltan")

    existentes = {_clave(r["texto"]) for r in listar(id_grupo, respetar_modo_familiar=False, incluir_especiales=False)}
    faltantes = [
        (new_id("R"), id_grupo, texto, dificultad, categoria)
        for texto, dificultad, categoria in DEFAULT_RETOS
        if _clave(texto) not in existentes
    ]
    if faltantes:
        db.execute_many(
            "INSERT INTO retos (id, id_grupo, texto, dificultad, categoria) VALUES (%s, %s, %s, %s, %s)",
            faltantes,
        )
    return len(faltantes)


def eliminar(id_grupo: str, id_reto: str, id_usuario_actor: str) -> None:
    """Saca un reto de la baraja del grupo.

    Solo admins: los retos no guardan quién los creó (los que vienen por
    defecto no son de nadie), así que no hay a quién más darle el permiso sin
    dejar que cualquiera le vacíe la baraja al grupo.
    """
    if especiales.es_especial(id_reto):
        raise PermissionError("Los retos de fechas especiales vienen con la app y no se pueden sacar")
    row = db.fetch_one("SELECT * FROM retos WHERE id = %s AND id_grupo = %s", (id_reto, id_grupo))
    if row is None:
        raise ValueError("Reto no encontrado en este grupo")

    grupo = grupos_svc.get_por_id(id_grupo)
    if grupo is None:
        raise ValueError("Grupo no encontrado")
    if not grupos_svc.es_admin(grupo, id_usuario_actor):
        raise PermissionError("Solo un admin del grupo puede borrar retos")

    db.execute("DELETE FROM retos WHERE id = %s", (id_reto,))
