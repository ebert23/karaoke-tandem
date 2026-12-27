"""Migración de las cuentas (Google o correo con Supabase Auth).

Agrega usuarios.auth_uid: el id de la cuenta ligada a cada persona del grupo.
Vacío = persona sin cuenta (entra solo con su nombre, como hasta ahora).
Idempotente: se puede correr las veces que haga falta.

Uso:
    cd backend
    python scripts/migrate_cuentas.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402

PASOS = [
    ("usuarios.auth_uid", "ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS auth_uid text NOT NULL DEFAULT ''"),
    (
        "una cuenta por grupo",
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_usuarios_grupo_auth ON usuarios(id_grupo, auth_uid) WHERE auth_uid <> ''",
    ),
]


def main() -> int:
    for nombre, sql in PASOS:
        db.execute(sql)
        print(f"[OK ] {nombre}")
    print("\nMigración completa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
