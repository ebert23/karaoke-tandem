"""Lógica de negocio de Usuarios. Cada usuario pertenece a un único grupo:
el mismo nombre en dos grupos distintos genera dos filas independientes.
"""
from .. import auth, db
from .ids import new_id


class NombreConCuenta(PermissionError):
    """Ese nombre ya está ligado a una cuenta: hay que iniciar sesión."""


class FaltaMigracion(RuntimeError):
    pass


def _row_to_out(row: dict) -> dict:
    return {
        "id": row["id"],
        "nombre": row["nombre"],
        "foto": row["foto"],
        "puntos_totales": row["puntos_totales"],
        "sesiones_jugadas": row["sesiones_jugadas"],
        # .get(): una base sin scripts/migrate_cuentas.py no tiene la columna.
        "con_cuenta": bool(row.get("auth_uid")),
    }


def listar(id_grupo: str) -> list[dict]:
    rows = db.fetch_all("SELECT * FROM usuarios WHERE id_grupo = %s", (id_grupo,))
    return [_row_to_out(r) for r in rows]


def get_por_id(id_grupo: str, id_usuario: str) -> dict | None:
    row = db.fetch_one("SELECT * FROM usuarios WHERE id = %s AND id_grupo = %s", (id_usuario, id_grupo))
    return _row_to_out(row) if row else None


def get_or_create(id_grupo: str, nombre: str, foto: str = "", verificar_cuenta: bool = False) -> dict:
    """Busca un usuario por nombre dentro del grupo (sin distinguir
    mayúsculas); lo crea si no existe."""
    nombre = nombre.strip()
    row = db.fetch_one(
        "SELECT * FROM usuarios WHERE id_grupo = %s AND lower(nombre) = lower(%s)",
        (id_grupo, nombre),
    )
    if row:
        # Si ese nombre ya es de alguien con cuenta, solo entra quien inició
        # sesión con esa cuenta: escribir el nombre ya no alcanza.
        # verificar_cuenta: solo en el ingreso por nombre; los usos internos
        # (anotar participantes de una sesión, ranking) buscan por nombre.
        dueño = row.get("auth_uid") or ""
        if verificar_cuenta and dueño and dueño != auth.uid_actual():
            raise NombreConCuenta(f"{row['nombre']} ya tiene cuenta. Inicia sesión para entrar con ese nombre.")
        return _row_to_out(row)
    id_usuario = new_id("U")
    db.execute(
        "INSERT INTO usuarios (id, id_grupo, nombre, foto, puntos_totales, sesiones_jugadas) "
        "VALUES (%s, %s, %s, %s, 0, 0)",
        (id_usuario, id_grupo, nombre, foto),
    )
    return {"id": id_usuario, "nombre": nombre, "foto": foto, "puntos_totales": 0, "sesiones_jugadas": 0}


def sumar_puntos(id_usuario: str, puntos: int) -> None:
    db.execute("UPDATE usuarios SET puntos_totales = puntos_totales + %s WHERE id = %s", (puntos, id_usuario))


def eliminar(id_grupo: str, id_usuario: str) -> None:
    row = db.fetch_one("SELECT id FROM usuarios WHERE id = %s AND id_grupo = %s", (id_usuario, id_grupo))
    if row is None:
        raise ValueError("Usuario no encontrado en este grupo")
    db.execute("DELETE FROM usuarios WHERE id = %s", (id_usuario,))


def incrementar_sesiones(id_usuario: str) -> None:
    db.execute("UPDATE usuarios SET sesiones_jugadas = sesiones_jugadas + 1 WHERE id = %s", (id_usuario,))


def _nombre_libre(id_grupo: str, nombre: str) -> str:
    """"Ana" si está libre en el grupo; si no, "Ana 2", "Ana 3"…"""
    usados = {r["nombre"].strip().lower() for r in db.fetch_all("SELECT nombre FROM usuarios WHERE id_grupo = %s", (id_grupo,))}
    if nombre.lower() not in usados:
        return nombre
    n = 2
    while f"{nombre} {n}".lower() in usados:
        n += 1
    return f"{nombre} {n}"


def entrar_con_cuenta(id_grupo: str, nombre: str = "", id_usuario_actual: str = "") -> dict:
    """Usuario del grupo ligado a la cuenta con la que se inició sesión.

    1. Si la cuenta ya tiene usuario en este grupo, ese.
    2. Si no, y el celular venía usando un usuario sin cuenta, se le liga
       (así no se pierden sus puntos ni su rol de admin).
    3. Si no, se crea uno con el nombre que eligió (o el de su cuenta).
    """
    cuenta = auth.cuenta_actual()
    if cuenta is None:
        raise PermissionError("Inicia sesión para continuar")
    uid = cuenta["uid"]
    try:
        row = db.fetch_one("SELECT * FROM usuarios WHERE id_grupo = %s AND auth_uid = %s", (id_grupo, uid))
    except Exception as e:  # psycopg.errors.UndefinedColumn
        if "auth_uid" in str(e):
            raise FaltaMigracion("Falta preparar la base para las cuentas: corre scripts/migrate_cuentas.py") from e
        raise
    if row:
        return _row_to_out(row)

    if id_usuario_actual:
        actual = db.fetch_one(
            "SELECT * FROM usuarios WHERE id = %s AND id_grupo = %s", (id_usuario_actual, id_grupo)
        )
        if actual and not (actual.get("auth_uid") or ""):
            db.execute("UPDATE usuarios SET auth_uid = %s WHERE id = %s", (uid, actual["id"]))
            actual["auth_uid"] = uid
            return _row_to_out(actual)

    # El email puede venir vacío (Spotify): entonces vale el nombre del
    # proveedor, y si tampoco hay, "Cantante".
    del_email = (cuenta.get("email") or "").split("@")[0]
    base = " ".join((nombre or cuenta.get("nombre") or del_email or "Cantante").split())[:40]
    nombre_final = _nombre_libre(id_grupo, base)
    id_usuario = new_id("U")
    db.execute(
        "INSERT INTO usuarios (id, id_grupo, nombre, foto, puntos_totales, sesiones_jugadas, auth_uid) "
        "VALUES (%s, %s, %s, '', 0, 0, %s)",
        (id_usuario, id_grupo, nombre_final, uid),
    )
    return {
        "id": id_usuario, "nombre": nombre_final, "foto": "", "puntos_totales": 0,
        "sesiones_jugadas": 0, "con_cuenta": True,
    }


def actor_valido(id_grupo: str, id_usuario: str) -> bool:
    """Que quien hace el request pueda actuar como ese usuario.

    Un usuario sin cuenta se sigue identificando solo por su id (como hasta
    ahora). Uno con cuenta exige la sesión de esa misma cuenta.
    """
    row = db.fetch_one("SELECT * FROM usuarios WHERE id = %s AND id_grupo = %s", (id_usuario, id_grupo))
    if row is None:
        return False
    dueño = row.get("auth_uid") or ""
    return not dueño or dueño == auth.uid_actual()
