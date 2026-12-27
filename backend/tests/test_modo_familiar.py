"""Pruebas unitarias del modo familiar (sin base de datos: db va simulado)."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from app import db  # noqa: F401,E402
except ImportError:
    # Sin las dependencias instaladas (psycopg, pydantic-settings) igual se
    # puede probar la lógica: estas pruebas reemplazan todas las llamadas a db.
    stub = types.ModuleType("app.db")
    for nombre in ("fetch_all", "fetch_one", "execute", "execute_many"):
        setattr(stub, nombre, lambda *a, **k: None)
    sys.modules["app.db"] = stub
    import app  # noqa: E402

    app.db = stub

from app.services import grupos as grupos_svc  # noqa: E402
from app.services import retos as retos_svc  # noqa: E402

BARAJA = [
    {"id": "R-1", "id_grupo": "G-1", "texto": "Canta como robot", "dificultad": "Fácil", "categoria": "Normal"},
    {"id": "R-2", "id_grupo": "G-1", "texto": "Un reto picante", "dificultad": "Media", "categoria": "Picante"},
    {"id": "R-3", "id_grupo": "G-1", "texto": "Un shot", "dificultad": "Fácil", "categoria": "Shots"},
    {"id": "R-4", "id_grupo": "G-1", "texto": "Todos al coro", "dificultad": "Fácil", "categoria": "Grupo"},
]


def _grupo(familiar: bool, admins=("U-admin",)) -> dict:
    return {
        "id": "G-1",
        "nombre": "Familia",
        "codigo": "123456",
        "foto": "",
        "admins": list(admins),
        "fecha_creacion": "2026-12-24 20:00:00",
        "modo": "grupo",
        "modo_familiar": familiar,
    }


class RetosModoFamiliarTest(unittest.TestCase):
    def setUp(self):
        # Sin fechas especiales de por medio: acá se prueba solo el filtro.
        parche = patch.object(retos_svc.especiales, "especiales_de_hoy", return_value=[])
        parche.start()
        self.addCleanup(parche.stop)

    def _listar(self, familiar: bool, **kwargs):
        with patch.object(retos_svc.db, "fetch_all", return_value=BARAJA), patch.object(
            retos_svc.grupos_svc, "get_por_id", return_value=_grupo(familiar)
        ):
            return retos_svc.listar("G-1", **kwargs)

    def test_sin_modo_familiar_salen_todas_las_categorias(self):
        categorias = {r["categoria"] for r in self._listar(False)}
        self.assertEqual(categorias, {"Normal", "Picante", "Shots", "Grupo"})

    def test_con_modo_familiar_no_salen_picante_ni_shots(self):
        categorias = {r["categoria"] for r in self._listar(True)}
        self.assertEqual(categorias, {"Normal", "Grupo"})

    def test_pedir_shots_en_modo_familiar_no_trae_nada(self):
        self.assertEqual(self._listar(True, categoria="Shots"), [])

    def test_chequeos_internos_ven_la_baraja_completa(self):
        self.assertEqual(len(self._listar(True, respetar_modo_familiar=False)), 4)

    def test_el_sorteo_nunca_trae_un_reto_adulto(self):
        with patch.object(retos_svc.db, "fetch_all", return_value=BARAJA), patch.object(
            retos_svc.grupos_svc, "get_por_id", return_value=_grupo(True)
        ):
            for _ in range(50):
                self.assertNotIn(retos_svc.aleatorio("G-1")["categoria"], {"Picante", "Shots"})

    def test_no_se_puede_crear_un_shot_en_modo_familiar(self):
        with patch.object(retos_svc.grupos_svc, "get_por_id", return_value=_grupo(True)), patch.object(
            retos_svc.db, "execute"
        ) as execute:
            with self.assertRaises(retos_svc.RetoNoPermitido):
                retos_svc.crear("G-1", "Tomate uno", "Fácil", "Shots")
            execute.assert_not_called()


class SetModoFamiliarTest(unittest.TestCase):
    def setUp(self):
        # El admin de estas pruebas no tiene cuenta (ver test_cuentas.py).
        p = patch.object(grupos_svc.usuarios_svc, "actor_valido", return_value=True)
        p.start()
        self.addCleanup(p.stop)

    def test_solo_un_admin_lo_puede_cambiar(self):
        with patch.object(grupos_svc, "get_por_id", return_value=_grupo(False)), patch.object(
            grupos_svc.db, "execute"
        ) as execute:
            with self.assertRaises(PermissionError):
                grupos_svc.set_modo_familiar("G-1", "U-otro", True)
            execute.assert_not_called()

    def test_un_admin_lo_prende(self):
        with patch.object(grupos_svc, "get_por_id", return_value=_grupo(False)), patch.object(
            grupos_svc.db, "execute"
        ) as execute, patch.object(grupos_svc.usuarios_svc, "listar", return_value=[]):
            resultado = grupos_svc.set_modo_familiar("G-1", "U-admin", True)
        self.assertTrue(resultado["modo_familiar"])
        execute.assert_called_once_with("UPDATE grupos SET modo_familiar = %s WHERE id = %s", (True, "G-1"))

    def test_sin_la_migracion_avisa_que_falta(self):
        error = Exception('column "modo_familiar" of relation "grupos" does not exist')
        with patch.object(grupos_svc, "get_por_id", return_value=_grupo(False)), patch.object(
            grupos_svc.db, "execute", side_effect=error
        ):
            with self.assertRaises(grupos_svc.FaltaMigracion):
                grupos_svc.set_modo_familiar("G-1", "U-admin", True)

    def test_una_base_sin_la_columna_lee_el_grupo_como_no_familiar(self):
        fila = _grupo(False)
        del fila["modo_familiar"]
        self.assertFalse(grupos_svc._row_to_out(fila)["modo_familiar"])


if __name__ == "__main__":
    unittest.main()
