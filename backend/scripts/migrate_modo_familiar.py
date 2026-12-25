"""Migración del modo familiar: agrega grupos.modo_familiar.

Idempotente (ADD COLUMN IF NOT EXISTS): se puede correr las veces que haga
falta. Todos los grupos que ya existen quedan con el modo familiar apagado,
así que nada cambia hasta que un admin lo prenda.

Uso:
    cd backend
    python scripts/migrate_modo_familiar.py

Requiere DATABASE_URL en el entorno (o backend/.env).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402


def main() -> int:
    db.execute("ALTER TABLE grupos ADD COLUMN IF NOT EXISTS modo_familiar boolean NOT NULL DEFAULT false")
    print("[OK ] grupos.modo_familiar")
    row = db.fetch_one("SELECT COUNT(*) AS n FROM grupos WHERE modo_familiar")
    print(f"grupos con modo familiar prendido: {row['n']} (esperado 0 en la primera corrida)")
    print("\nMigración completa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
