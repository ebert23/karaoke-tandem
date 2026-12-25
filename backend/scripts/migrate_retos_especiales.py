"""Migración del modo familiar y de los retos de cumpleaños.

Agrega a grupos:
  - modo_familiar: oculta los retos Picante y Shots en todo el grupo.
  - cumpleanero / cumpleanero_fecha: quién cumple años hoy.

Idempotente (ADD COLUMN IF NOT EXISTS): se puede correr las veces que haga
falta. Los grupos que ya existen quedan con todo apagado, así que nada cambia
hasta que alguien lo use.

Uso:
    cd backend
    python scripts/migrate_retos_especiales.py

Requiere DATABASE_URL en el entorno (o backend/.env).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402

PASOS = [
    ("grupos.modo_familiar", "ALTER TABLE grupos ADD COLUMN IF NOT EXISTS modo_familiar boolean NOT NULL DEFAULT false"),
    ("grupos.cumpleanero", "ALTER TABLE grupos ADD COLUMN IF NOT EXISTS cumpleanero text NOT NULL DEFAULT ''"),
    ("grupos.cumpleanero_fecha", "ALTER TABLE grupos ADD COLUMN IF NOT EXISTS cumpleanero_fecha text NOT NULL DEFAULT ''"),
]


def main() -> int:
    for nombre, sql in PASOS:
        db.execute(sql)
        print(f"[OK ] {nombre}")
    row = db.fetch_one("SELECT COUNT(*) AS n FROM grupos WHERE modo_familiar")
    print(f"\ngrupos con modo familiar prendido: {row['n']} (esperado 0 en la primera corrida)")
    print("Migración completa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
