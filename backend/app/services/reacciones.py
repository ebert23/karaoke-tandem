"""Reacciones en vivo: aplausos, fuego, "¡otra!"… que el público manda desde
el celular mientras alguien canta, y que la TV muestra flotando.

Cada reacción va atada a UNA interpretación (la fila de canciones_sesion),
no a la canción: así un duelo, o la misma canción repetida más tarde en la
noche, arrancan de cero.

La TV pide solo las nuevas (`desde` = el último id que ya vio) cada pocos
segundos, así que el sondeo es barato aunque haya muchas.
"""
from .. import db

# tipo → emoji. El orden es el de los botones en el celular.
TIPOS = {
    "aplauso": "👏",
    "fuego": "🔥",
    "corazon": "❤️",
    "risa": "😂",
    "otra": "🔁",
}

# Tope por persona: más de esto en 10 segundos se descarta en silencio. Da
# para aplaudir con ganas sin que alguien llene la pantalla él solo.
MAX_POR_VENTANA = 8
VENTANA_SEG = 10

# Cuántas nuevas devuelve como mucho una consulta de la TV.
MAX_NUEVAS = 60


class FaltaMigracion(RuntimeError):
    """La base todavía no tiene la tabla de reacciones."""


def _traducir_error(e: Exception) -> None:
    if "reacciones" in str(e) and ("does not exist" in str(e) or "no existe" in str(e)):
        raise FaltaMigracion(
            "Falta preparar la base para las reacciones: corre scripts/migrate_reacciones.py"
        ) from e


def reaccionar(id_grupo: str, id_sesion: str, id_fila: int, id_usuario: str, tipo: str) -> dict:
    """Guarda una reacción. Devuelve {"aceptada": bool}.

    Se rechaza (sin error, para no molestar a quien aplaude) si la canción ya
    no está sonando, si la persona no es del grupo o si pasó el tope. Todo en
    una sola consulta: el botón tiene que sentirse instantáneo.
    """
    if tipo not in TIPOS:
        raise ValueError("Reacción desconocida")
    try:
        fila = db.fetch_one(
            "INSERT INTO reacciones (id_grupo, id_sesion, id_fila, id_usuario, nombre, tipo) "
            "SELECT cs.id_grupo, cs.id_sesion, cs.id, u.id, u.nombre, %s "
            "FROM canciones_sesion cs JOIN usuarios u ON u.id = %s AND u.id_grupo = cs.id_grupo "
            "WHERE cs.id = %s AND cs.id_sesion = %s AND cs.id_grupo = %s AND cs.estado = 'Pendiente' "
            "AND (SELECT count(*) FROM reacciones r WHERE r.id_fila = cs.id AND r.id_usuario = u.id "
            f"     AND r.creado > now() - interval '{VENTANA_SEG} seconds') < %s "
            "RETURNING id",
            (tipo, id_usuario, id_fila, id_sesion, id_grupo, MAX_POR_VENTANA),
        )
    except Exception as e:  # psycopg.errors.UndefinedTable sin importar psycopg acá
        _traducir_error(e)
        raise
    return {"aceptada": fila is not None}


def listar(id_grupo: str, id_sesion: str, id_fila: int, desde: int = 0) -> dict:
    """Las reacciones nuevas (id > desde) y los totales de la interpretación.

    {"reacciones": [{id, tipo, nombre}], "totales": {tipo: n}, "ultimo": id}
    """
    try:
        filas = db.fetch_all(
            "WITH todas AS ("
            "  SELECT id, tipo, nombre FROM reacciones"
            "  WHERE id_fila = %s AND id_sesion = %s AND id_grupo = %s"
            ") "
            "(SELECT 'nueva' AS k, id, tipo, nombre, 0 AS n FROM todas WHERE id > %s ORDER BY id DESC LIMIT %s) "
            "UNION ALL "
            "SELECT 'total', max(id), tipo, '', count(*) FROM todas GROUP BY tipo",
            (id_fila, id_sesion, id_grupo, desde, MAX_NUEVAS),
        )
    except Exception as e:
        _traducir_error(e)
        raise
    nuevas = sorted(
        ({"id": f["id"], "tipo": f["tipo"], "nombre": f["nombre"]} for f in filas if f["k"] == "nueva"),
        key=lambda r: r["id"],
    )
    totales = {f["tipo"]: int(f["n"]) for f in filas if f["k"] == "total"}
    ultimo = max([desde] + [int(f["id"] or 0) for f in filas])
    return {"reacciones": nuevas, "totales": totales, "ultimo": ultimo}
