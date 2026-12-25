"""Migración de las reacciones en vivo: crea la tabla reacciones.

Idempotente (IF NOT EXISTS): se puede correr las veces que haga falta.

Uso:
    cd backend
    python scripts/migrate_reacciones.py

Requiere DATABASE_URL en el entorno (o backend/.env).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402

PASOS = [
    (
        "tabla reacciones",
        "CREATE TABLE IF NOT EXISTS reacciones ("
        " id bigserial PRIMARY KEY,"
        " id_grupo text NOT NULL REFERENCES grupos(id),"
        " id_sesion text NOT NULL REFERENCES sesiones(id_sesion),"
        " id_fila bigint NOT NULL REFERENCES canciones_sesion(id) ON DELETE CASCADE,"
        " id_usuario text NOT NULL,"
        " nombre text NOT NULL DEFAULT '',"
        " tipo text NOT NULL,"
        " creado timestamptz NOT NULL DEFAULT now()"
        ")",
    ),
    ("índice reacciones(id_fila, id)", "CREATE INDEX IF NOT EXISTS idx_reacciones_fila ON reacciones(id_fila, id)"),
]


def main() -> int:
    for nombre, sql in PASOS:
        db.execute(sql)
        print(f"[OK ] {nombre}")
    print("\nMigración completa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
