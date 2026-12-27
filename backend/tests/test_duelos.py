"""Pruebas de los duelos (sin base de datos: una base falsa en memoria)."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import _stubs  # noqa: E402

_stubs.instalar()

from app.services import sesiones as svc  # noqa: E402

SESION = {"id_sesion": "S-1", "id_grupo": "G-1", "estado": "Activa", "participantes": ["Ana", "Luis"], "turno_actual": 0}


class BaseFalsa:
    """Lo justo de canciones_sesion para seguir un duelo de punta a punta."""

    def __init__(self, filas=None):
        self.filas = list(filas or [])
        self.siguiente_id = 100

    def fetch_one(self, sql, params=()):
        if sql.startswith("SELECT * FROM sesiones"):
            return dict(SESION)
        if "estado IN ('Pendiente', 'Espera') LIMIT 1" in sql:
            return next(({"id": f["id"]} for f in self.filas if f["estado"] in ("Pendiente", "Espera")), None)
        if sql.startswith("SELECT id FROM canciones WHERE"):
            return {"id": params[0]} if params[0].startswith("C-") else None
        if sql.startswith("INSERT INTO canciones_sesion"):
            fila = self._insertar(params, "Pendiente", "A")
            return dict(fila)
        if sql.startswith("UPDATE canciones_sesion SET puntuacion"):
            fila = self._fila(params[1])
            if fila["estado"] != "Pendiente":
                return None
            fila.update(puntuacion=params[0], estado="Cantada")
            return {"id": fila["id"]}
        if "COUNT(*) AS n" in sql:
            return {"n": sum(1 for f in self.filas if f["estado"] != "Espera")}
        if "estado = 'Pendiente'" in sql and "ORDER BY id ASC" in sql:
            return next((dict(f) for f in self.filas if f["id_cancion"] == params[1] and f["estado"] == "Pendiente"), None)
        if "ORDER BY (estado IN" in sql:
            candidatas = [f for f in self.filas if f["id_cancion"] == params[1]]
            candidatas.sort(key=lambda f: (f["estado"] in ("Pendiente", "En cola"), f["id"]), reverse=True)
            return dict(candidatas[0]) if candidatas else None
        return None

    def fetch_all(self, sql, params=()):
        if sql.startswith("SELECT id_cancion, estado FROM canciones_sesion"):
            return [{"id_cancion": f["id_cancion"], "estado": f["estado"]} for f in self.filas]
        if sql.startswith("SELECT id_usuario, puntuacion FROM votos_turno"):
            return []
        return []

    def execute(self, sql, params=()):
        if sql.startswith("INSERT INTO canciones_sesion") and "'Espera', %s, 'B'" in sql:
            self._insertar((params[0], params[1], params[2], 0, params[3], params[4]), "Espera", "B")
        elif sql.startswith("UPDATE canciones_sesion SET puntuacion"):
            self._fila(params[1]).update(puntuacion=params[0], estado="Cantada")
        elif sql.startswith("UPDATE canciones_sesion SET estado = 'Saltada'"):
            self._fila(params[0])["estado"] = "Saltada"
        elif sql.startswith("UPDATE canciones_sesion SET estado = 'Pendiente', turno"):
            for f in self.filas:
                if f["id_duelo"] == params[2] and f["lado"] == "B" and f["estado"] == "Espera":
                    f.update(estado="Pendiente", turno=params[0])
        elif sql.startswith("DELETE FROM canciones_sesion"):
            self.filas = [f for f in self.filas if not (f["id_duelo"] == params[1] and f["lado"] == "B" and f["estado"] == "Espera")]

    def _insertar(self, params, estado, lado):
        id_sesion, id_grupo, id_cancion, turno, cantada_por, id_duelo = params
        self.siguiente_id += 1
        fila = {
            "id": self.siguiente_id, "id_sesion": id_sesion, "id_grupo": id_grupo, "id_cancion": id_cancion,
            "turno": turno, "cantada_por": cantada_por, "puntuacion": None, "estado": estado,
            "id_duelo": id_duelo, "lado": lado,
        }
        self.filas.append(fila)
        return fila

    def _fila(self, id_fila):
        return next(f for f in self.filas if f["id"] == id_fila)


class DueloTest(unittest.TestCase):
    def setUp(self):
        self.base = BaseFalsa()
        parches = [
            patch.object(svc.db, "fetch_one", side_effect=self.base.fetch_one),
            patch.object(svc.db, "fetch_all", side_effect=self.base.fetch_all),
            patch.object(svc.db, "execute", side_effect=self.base.execute),
            patch.object(svc, "_requiere_admin", return_value=None),
            patch.object(svc.canciones_svc, "get_por_id", return_value={"id": "C-1", "titulo": "Tema"}),
            patch.object(svc.canciones_svc, "registrar_cantada", return_value=None),
            patch.object(svc.usuarios_svc, "get_or_create", side_effect=lambda g, n: {"id": n}),
            patch.object(svc.usuarios_svc, "sumar_puntos", return_value=None),
        ]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)

    def _estados(self):
        return {f["lado"]: f["estado"] for f in self.base.filas}

    def test_crear_deja_a_cantando_y_b_esperando(self):
        turno = svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], ["Luis", "Rosa"], "C-1")
        self.assertEqual(turno["lado"], "A")
        self.assertEqual(turno["estado"], "Pendiente")
        self.assertEqual(self._estados(), {"A": "Pendiente", "B": "Espera"})
        self.assertEqual(self.base.filas[1]["cantada_por"], "Luis, Rosa")

    def test_al_cantar_a_le_toca_a_b(self):
        svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], ["Luis"], "C-1")
        svc.marcar_cantada("G-1", "S-1", "C-1", 7)
        self.assertEqual(self._estados(), {"A": "Cantada", "B": "Pendiente"})
        self.assertEqual(self.base.filas[1]["turno"], 2)
        svc.marcar_cantada("G-1", "S-1", "C-1", 9)
        self.assertEqual(self._estados(), {"A": "Cantada", "B": "Cantada"})

    def test_saltar_a_suspende_el_duelo(self):
        svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], ["Luis"], "C-1")
        svc.saltar("G-1", "S-1", "C-1")
        self.assertEqual(self._estados(), {"A": "Saltada"})

    def test_no_se_puede_estar_en_los_dos_lados(self):
        with self.assertRaises(ValueError):
            svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], [" ana "], "C-1")

    def test_cada_lado_necesita_gente(self):
        with self.assertRaises(ValueError):
            svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], ["  "], "C-1")

    def test_no_empieza_si_hay_un_turno_en_curso(self):
        self.base.filas.append({"id": 1, "id_cancion": "C-9", "estado": "Pendiente", "id_duelo": "", "lado": ""})
        with self.assertRaises(ValueError):
            svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], ["Luis"], "C-1")

    def test_cancion_de_otro_grupo(self):
        with self.assertRaises(ValueError):
            svc.crear_duelo("G-1", "S-1", "U-admin", ["Ana"], ["Luis"], "X-otro")


class PromediosDueloTest(unittest.TestCase):
    def test_desempata_con_decimales(self):
        filas = [
            {"id": 1, "id_cancion": "C-1", "turno": 3, "puntuacion": 7, "estado": "Cantada", "id_duelo": "D-1"},
            {"id": 2, "id_cancion": "C-1", "turno": 4, "puntuacion": 7, "estado": "Cantada", "id_duelo": "D-1"},
            {"id": 3, "id_cancion": "C-2", "turno": 5, "puntuacion": 8, "estado": "Cantada", "id_duelo": ""},
        ]
        votos = [{"id_cancion": "C-1", "turno": 3, "promedio": 7.4}, {"id_cancion": "C-1", "turno": 4, "promedio": 6.6}]
        with patch.object(svc.db, "fetch_all", return_value=votos):
            self.assertEqual(svc._promedios_de_duelos("S-1", filas), {1: 7.4, 2: 6.6})


if __name__ == "__main__":
    unittest.main()
