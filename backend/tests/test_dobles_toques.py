"""Dos toques casi juntos en "Siguiente" o en "Cantada" no duplican nada."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import _stubs  # noqa: E402

_stubs.instalar()

from app.services import sesiones as svc  # noqa: E402


class FakeDB:
    """Sesión con una canción en cola. Simula el UPDATE condicional de
    Postgres: solo gana quien todavía ve el valor esperado."""

    def __init__(self):
        self.turno_actual = 0
        self.filas = [
            {"id": 1, "id_sesion": "S", "id_grupo": "G", "id_cancion": "C-1", "orden": 1, "turno": 0,
             "cantada_por": "", "puntuacion": None, "estado": "En cola", "id_mesa": None,
             "id_duelo": "", "lado": ""},
        ]
        self.puntos = []

    def sesion(self):
        return {"id_sesion": "S", "id_grupo": "G", "estado": "Activa", "turno_actual": self.turno_actual,
                "participantes": ["Ana", "Luis"]}

    def fetch_one(self, sql, params=()):
        if sql.startswith("SELECT * FROM sesiones"):
            return self.sesion()
        if sql.startswith("UPDATE sesiones SET turno_actual = turno_actual + 1"):
            if self.turno_actual != params[1]:
                return None
            self.turno_actual += 1
            return {"turno_actual": self.turno_actual}
        if "estado = 'Pendiente'" in sql and sql.startswith("SELECT * FROM canciones_sesion"):
            return next((dict(f) for f in self.filas if f["estado"] == "Pendiente"), None)
        if "estado = 'En cola'" in sql:
            return next((dict(f) for f in self.filas if f["estado"] == "En cola"), None)
        if sql.startswith("UPDATE canciones_sesion SET puntuacion"):
            f = next(f for f in self.filas if f["id"] == params[1])
            if f["estado"] != "Pendiente":
                return None
            f.update(puntuacion=params[0], estado="Cantada")
            return {"id": f["id"]}
        if sql.startswith("SELECT * FROM canciones_sesion WHERE id = %s"):
            return dict(next(f for f in self.filas if f["id"] == params[0]))
        raise AssertionError(sql)

    def fetch_all(self, sql, params=()):
        if sql.startswith("SELECT id_cancion, estado FROM canciones_sesion"):
            return [{"id_cancion": f["id_cancion"], "estado": f["estado"]} for f in self.filas]
        raise AssertionError(sql)

    def execute(self, sql, params=()):
        if sql.startswith("UPDATE canciones_sesion SET turno = %s, cantada_por"):
            f = next(f for f in self.filas if f["id"] == params[2])
            f.update(turno=params[0], cantada_por=params[1], estado="Pendiente")
            return
        raise AssertionError(sql)


class DoblesToquesTest(unittest.TestCase):
    def setUp(self):
        self.base = FakeDB()
        for nombre in ("fetch_one", "fetch_all", "execute"):
            p = patch.object(svc.db, nombre, getattr(self.base, nombre))
            p.start()
            self.addCleanup(p.stop)
        for p in (
            patch.object(svc, "_requiere_admin", return_value=None),
            patch.object(svc, "_turno_to_out", side_effect=lambda r: dict(r)),
            patch.object(svc.canciones_svc, "registrar_cantada", return_value=None),
            patch.object(svc.usuarios_svc, "get_or_create", side_effect=lambda g, n: {"id": n}),
            patch.object(svc.usuarios_svc, "sumar_puntos", side_effect=lambda u, p: self.base.puntos.append((u, p))),
            patch.object(svc, "votos_turno", return_value={"votos": [], "promedio": None}),
            patch.object(svc.time, "sleep", return_value=None),
        ):
            p.start()
            self.addCleanup(p.stop)

    def test_segundo_siguiente_que_llega_tarde_recibe_el_mismo_turno(self):
        primero = svc.siguiente_cancion("G", "S", "U", "cola")
        segundo = svc.siguiente_cancion("G", "S", "U", "cola")
        self.assertEqual(primero["id"], segundo["id"])
        self.assertEqual(self.base.turno_actual, 1)

    def test_si_otro_ya_reclamo_el_turno_no_arma_otro(self):
        # El otro toque ya subió turno_actual pero todavía no movió la fila:
        # este pedido pierde el reclamo y espera, sin tocar la cola.
        sesion_vieja = self.base.sesion()
        self.base.turno_actual = 1
        with patch.object(self.base, "sesion", return_value=sesion_vieja):
            with self.assertRaises(ValueError):
                svc.siguiente_cancion("G", "S", "U", "cola")
        self.assertEqual(self.base.filas[0]["estado"], "En cola")
        self.assertEqual(self.base.turno_actual, 1)

    def test_doble_cantada_suma_una_sola_vez(self):
        svc.siguiente_cancion("G", "S", "U", "cola")
        fila = svc._turno_pendiente  # noqa: F841  (la ruta real busca la fila Pendiente)
        with patch.object(svc, "_turno_pendiente", return_value=dict(self.base.filas[0])):
            svc.marcar_cantada("G", "S", "C-1", 8)
            svc.marcar_cantada("G", "S", "C-1", 8)
        self.assertEqual(self.base.puntos, [("Ana", 8)])


if __name__ == "__main__":
    unittest.main()


class SorteoTest(unittest.TestCase):
    def cancion(self, id_, por, veces):
        return {"id": id_, "agregado_por": por, "veces_cantada": veces}

    def test_prefiere_las_nunca_cantadas_aunque_sean_de_otro(self):
        todas = [self.cancion("A1", "Ana", 3), self.cancion("L1", "Luis", 0)]
        for _ in range(20):
            self.assertEqual(svc._sortear(todas, set(), [], "Ana")["id"], "L1")

    def test_entre_las_propias_nunca_cantadas_primero(self):
        todas = [self.cancion("A1", "Ana", 0), self.cancion("A2", "Ana", 2), self.cancion("L1", "Luis", 0)]
        for _ in range(20):
            self.assertEqual(svc._sortear(todas, set(), [], "Ana")["id"], "A1")

    def test_si_todas_se_cantaron_elige_la_menos_cantada(self):
        todas = [self.cancion("A1", "Ana", 5), self.cancion("A2", "Ana", 1)]
        for _ in range(20):
            self.assertEqual(svc._sortear(todas, set(), [], "Ana")["id"], "A2")

    def test_no_repite_lo_de_esta_noche_mientras_haya_otras(self):
        todas = [self.cancion("A1", "Ana", 0), self.cancion("A2", "Ana", 4)]
        for _ in range(20):
            self.assertEqual(svc._sortear(todas, {"A1"}, [], "Ana")["id"], "A2")
