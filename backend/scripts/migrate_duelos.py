"""Migración de los duelos: agrega canciones_sesion.id_duelo y .lado.

Idempotente (ADD COLUMN IF NOT EXISTS): se puede correr las veces que haga
falta. Los turnos que ya existen quedan como turnos normales (sin duelo).

Uso:
    cd backend
    python scripts/migrate_duelos.py

Requiere DATABASE_URL en el entorno (o backend/.env).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402

PASOS = [
    ("canciones_sesion.id_duelo", "ALTER TABLE canciones_sesion ADD COLUMN IF NOT EXISTS id_duelo text NOT NULL DEFAULT ''"),
    ("canciones_sesion.lado", "ALTER TABLE canciones_sesion ADD COLUMN IF NOT EXISTS lado text NOT NULL DEFAULT ''"),
]


def main() -> int:
    for nombre, sql in PASOS:
        db.execute(sql)
        print(f"[OK ] {nombre}")
    print("\nMigración completa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
