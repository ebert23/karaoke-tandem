"""Pruebas de los retos de fechas especiales (temporadas y cumpleaños)."""
import sys
import types
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from app import db  # noqa: F401,E402
except ImportError:
    stub = types.ModuleType("app.db")
    for nombre in ("fetch_all", "fetch_one", "execute", "execute_many"):
        setattr(stub, nombre, lambda *a, **k: None)
    sys.modules["app.db"] = stub
    import app  # noqa: E402

    app.db = stub

from app import retos_especiales as esp  # noqa: E402
from app.services import retos as retos_svc  # noqa: E402


def _temporada(dia: date):
    t = esp.temporada_activa(dia)
    return t["id"] if t else None


class TemporadasTest(unittest.TestCase):
    def test_fechas_de_cada_temporada(self):
        casos = {
            date(2026, 12, 24): "navidad",
            date(2026, 12, 1): "navidad",
            date(2026, 12, 26): "navidad",
            date(2026, 12, 31): "anio_nuevo",
            date(2027, 1, 6): "anio_nuevo",
            date(2027, 1, 7): None,
            date(2027, 2, 14): "amor_amistad",
            date(2027, 7, 28): "fiestas_patrias",
            date(2027, 10, 31): "criolla_halloween",
            date(2027, 3, 15): None,
        }
        for dia, esperado in casos.items():
            with self.subTest(dia=dia):
                self.assertEqual(_temporada(dia), esperado)

    def test_ano_nuevo_cruza_el_cambio_de_anio(self):
        self.assertEqual(esp.temporada_activa(date(2026, 12, 28))["hasta"], "2027-01-06")
        self.assertEqual(esp.temporada_activa(date(2027, 1, 2))["hasta"], "2027-01-06")

    def test_dia_de_la_madre_es_la_semana_del_segundo_domingo_de_mayo(self):
        # En 2027 el segundo domingo de mayo es el 9.
        self.assertEqual(_temporada(date(2027, 5, 3)), "dia_madre")
        self.assertEqual(_temporada(date(2027, 5, 9)), "dia_madre")
        self.assertIsNone(_temporada(date(2027, 5, 10)))

    def test_dia_del_padre_es_la_semana_del_tercer_domingo_de_junio(self):
        # En 2027 el tercer domingo de junio es el 20.
        self.assertEqual(_temporada(date(2027, 6, 20)), "dia_padre")
        self.assertIsNone(_temporada(date(2027, 6, 21)))

    def test_ids_estables_y_unicos(self):
        ids = [r["id"] for r in esp.temporada_activa(date(2026, 12, 24))["retos"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(esp.es_especial(i) for i in ids))

    def test_todas_las_categorias_son_validas(self):
        validas = set(retos_svc.CATEGORIAS)
        for _, _, _, retos in esp.TEMPORADAS:
            for _, dificultad, categoria in retos:
                self.assertIn(categoria, validas)
                self.assertIn(dificultad, {"Fácil", "Medio", "Difícil"})


class CumpleanosTest(unittest.TestCase):
    def test_vale_solo_el_dia_que_se_anoto(self):
        grupo = {"cumpleanero": "Ana", "cumpleanero_fecha": "2026-12-24"}
        self.assertEqual(esp.cumpleanero_de_hoy(grupo, date(2026, 12, 24)), "Ana")
        self.assertEqual(esp.cumpleanero_de_hoy(grupo, date(2026, 12, 25)), "")

    def test_los_retos_llevan_el_nombre(self):
        retos = esp.retos_cumpleanos("Ana")
        self.assertTrue(all("{nombre}" not in r["texto"] for r in retos))
        self.assertTrue(any("Ana" in r["texto"] for r in retos))
        self.assertEqual(retos[0]["especial"], "🎂 Cumpleaños de Ana")


BARAJA = [
    {"id": "R-1", "id_grupo": "G-1", "texto": "Canta como robot", "dificultad": "Fácil", "categoria": "Normal"},
    {"id": "R-2", "id_grupo": "G-1", "texto": "Un shot", "dificultad": "Fácil", "categoria": "Shots"},
]


class ListarConEspecialesTest(unittest.TestCase):
    def _listar(self, grupo, dia, **kwargs):
        with patch.object(retos_svc.db, "fetch_all", return_value=BARAJA), patch.object(
            retos_svc.grupos_svc, "get_por_id", return_value=grupo
        ), patch.object(esp, "hoy_lima", return_value=dia):
            return retos_svc.listar("G-1", **kwargs)

    def test_en_navidad_se_suman_los_retos_navidenos(self):
        retos = self._listar({"modo_familiar": False}, date(2026, 12, 24))
        self.assertGreater(len(retos), 2)
        self.assertTrue(any(r.get("especial") == "🎄 Navidad" for r in retos))

    def test_fuera_de_temporada_solo_la_baraja(self):
        self.assertEqual(len(self._listar({"modo_familiar": False}, date(2027, 3, 15))), 2)

    def test_categoria_especial_trae_solo_los_de_fecha(self):
        retos = self._listar({"modo_familiar": False}, date(2026, 12, 24), categoria="Especial")
        self.assertTrue(retos and all(r.get("especial") for r in retos))

    def test_el_modo_familiar_tambien_filtra_los_especiales(self):
        grupo = {"modo_familiar": True, "cumpleanero": "Ana", "cumpleanero_fecha": "2026-12-31"}
        retos = self._listar(grupo, date(2026, 12, 31))
        self.assertTrue(any(r.get("especial", "").startswith("🎂") for r in retos))
        self.assertFalse([r for r in retos if r["categoria"] in ("Shots", "Picante")])

    def test_no_se_puede_borrar_un_especial(self):
        with self.assertRaises(PermissionError):
            retos_svc.eliminar("G-1", "E-navidad-01", "U-admin")


class SetCumpleaneroTest(unittest.TestCase):
    def test_alguien_de_fuera_no_puede(self):
        with patch.object(retos_svc.grupos_svc, "get_por_id", return_value={"id": "G-1"}), patch.object(
            retos_svc.grupos_svc.usuarios_svc, "get_por_id", return_value=None
        ), patch.object(retos_svc.db, "execute") as execute:
            with self.assertRaises(PermissionError):
                retos_svc.set_cumpleanero("G-1", "U-x", "Ana")
            execute.assert_not_called()

    def test_un_miembro_lo_anota_con_la_fecha_de_hoy(self):
        with patch.object(retos_svc.grupos_svc, "get_por_id", return_value={"id": "G-1"}), patch.object(
            retos_svc.grupos_svc.usuarios_svc, "get_por_id", return_value={"id": "U-1"}
        ), patch.object(retos_svc.db, "execute") as execute, patch.object(
            esp, "hoy_lima", return_value=date(2026, 12, 24)
        ), patch.object(retos_svc, "estado_especiales", return_value={}):
            retos_svc.set_cumpleanero("G-1", "U-1", "  Ana   María ")
        execute.assert_called_once_with(
            "UPDATE grupos SET cumpleanero = %s, cumpleanero_fecha = %s WHERE id = %s",
            ("Ana María", "2026-12-24", "G-1"),
        )


if __name__ == "__main__":
    unittest.main()
