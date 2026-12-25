"""Pruebas de las reacciones en vivo (sin base: se simula db)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import _stubs  # noqa: E402

_stubs.instalar()

from app.services import reacciones  # noqa: E402


class ReaccionarTest(unittest.TestCase):
    def test_tipo_desconocido(self):
        with self.assertRaises(ValueError):
            reacciones.reaccionar("G", "S", 1, "U", "bomba")

    def test_aceptada_o_descartada(self):
        with patch.object(reacciones.db, "fetch_one", return_value={"id": 7}) as q:
            self.assertEqual(reacciones.reaccionar("G", "S", 1, "U", "aplauso"), {"aceptada": True})
            sql, params = q.call_args.args
            self.assertIn("estado = 'Pendiente'", sql)
            self.assertEqual(params, ("aplauso", "U", 1, "S", "G", reacciones.MAX_POR_VENTANA))
        with patch.object(reacciones.db, "fetch_one", return_value=None):
            self.assertEqual(reacciones.reaccionar("G", "S", 1, "U", "otra"), {"aceptada": False})

    def test_sin_tabla_avisa_migracion(self):
        with patch.object(reacciones.db, "fetch_one", side_effect=Exception('relation "reacciones" does not exist')):
            with self.assertRaises(reacciones.FaltaMigracion):
                reacciones.reaccionar("G", "S", 1, "U", "fuego")


class ListarTest(unittest.TestCase):
    def test_arma_nuevas_y_totales(self):
        filas = [
            {"k": "nueva", "id": 12, "tipo": "otra", "nombre": "Ana", "n": 0},
            {"k": "nueva", "id": 11, "tipo": "aplauso", "nombre": "Luis", "n": 0},
            {"k": "total", "id": 12, "tipo": "otra", "nombre": "", "n": 1},
            {"k": "total", "id": 11, "tipo": "aplauso", "nombre": "", "n": 4},
        ]
        with patch.object(reacciones.db, "fetch_all", return_value=filas):
            r = reacciones.listar("G", "S", 1, desde=10)
        self.assertEqual([x["id"] for x in r["reacciones"]], [11, 12])
        self.assertEqual(r["totales"], {"otra": 1, "aplauso": 4})
        self.assertEqual(r["ultimo"], 12)

    def test_sin_nada_mantiene_desde(self):
        with patch.object(reacciones.db, "fetch_all", return_value=[]):
            self.assertEqual(reacciones.listar("G", "S", 1, desde=5), {"reacciones": [], "totales": {}, "ultimo": 5})


if __name__ == "__main__":
    unittest.main()
