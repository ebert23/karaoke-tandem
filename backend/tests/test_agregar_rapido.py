"""Pruebas de la búsqueda solo karaoke y del género automático."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import _stubs  # noqa: E402

_stubs.instalar()

try:
    from app import youtube_client  # noqa: E402
except ImportError:  # sin pydantic-settings instalado
    youtube_client = None

from app import genero  # noqa: E402


@unittest.skipIf(youtube_client is None, "faltan dependencias del backend")
class BusquedaKaraokeTest(unittest.TestCase):
    def test_agrega_karaoke_si_no_lo_escribieron(self):
        self.assertEqual(youtube_client.consulta_karaoke("  vivir mi  vida "), "vivir mi vida karaoke")
        self.assertEqual(youtube_client.consulta_karaoke("Vivir mi vida KARAOKE"), "Vivir mi vida KARAOKE")

    def test_reconoce_versiones_karaoke(self):
        self.assertTrue(youtube_client.es_karaoke("Marc Anthony - Vivir Mi Vida (Karaoke Version)"))
        self.assertTrue(youtube_client.es_karaoke("Vivir mi vida - Pista con letra"))
        self.assertFalse(youtube_client.es_karaoke("Marc Anthony - Vivir Mi Vida (Official Video)"))
        self.assertFalse(youtube_client.es_karaoke("Despistados en vivo"))


class TraducirGeneroTest(unittest.TestCase):
    def test_generos_de_itunes(self):
        casos = {
            "Salsa y Tropical": "Salsa",
            "Urbano latino": "Reggaetón",
            "Pop Latino": "Pop",
            "Rock y alternativo": "Rock",
            "Baladas y boleros": "Balada",
            "Regional Mexicano": "Banda",
            "Hip-Hop/Rap": "Rap",
            "R&B/Soul": "R&B",
            "Cumbia": "Cumbia",
            "Música Andina": "Música Andina",
            "Músicas del mundo": "",
            "Latina": "",
        }
        for itunes, esperado in casos.items():
            with self.subTest(itunes=itunes):
                self.assertEqual(genero.traducir_genero_itunes(itunes), esperado)


class AdivinarTest(unittest.TestCase):
    def test_primero_el_genero_que_ya_usa_el_grupo(self):
        filas = [{"artista": "Grupo 5", "genero": "Cumbia"}, {"artista": "grupo 5", "genero": "Cumbia"}]
        with patch.object(genero.db, "fetch_all", return_value=filas), patch.object(genero, "_de_itunes") as itunes:
            self.assertEqual(genero.adivinar("Motor y Motivo", "Grupo 5", "G-1"), {"genero": "Cumbia", "fuente": "grupo"})
            itunes.assert_not_called()

    def test_despues_el_catalogo_de_la_app(self):
        with patch.object(genero.db, "fetch_all", return_value=[]), patch.object(genero, "_de_itunes") as itunes:
            r = genero.adivinar("Algo", "José José", "G-1")
        self.assertEqual(r["fuente"], "catalogo")
        itunes.assert_not_called()

    def test_catalogo_usa_el_genero_de_la_cancion(self):
        with patch.object(genero.db, "fetch_all", return_value=[]):
            self.assertEqual(genero.adivinar("Vivir mi vida", "Marc Anthony", None)["genero"], "Salsa")
            # Los géneros del catálogo quedan en la lista de la app.
            self.assertIn(genero.adivinar("x", "Bad Bunny", None)["genero"], {"Reggaetón", "Pop", "Rap"})

    def test_despues_itunes(self):
        respuesta = MagicMock()
        respuesta.json.return_value = {
            "results": [
                {"artistName": "Otro", "primaryGenreName": "Pop"},
                {"artistName": "Artista Inventado", "primaryGenreName": "Salsa y Tropical"},
            ]
        }
        with patch.object(genero.db, "fetch_all", return_value=[]), patch.object(genero.httpx, "get", return_value=respuesta):
            r = genero.adivinar("Tema", "Alguien Sin Coincidencia", "G-1")
        self.assertEqual(r, {"genero": "Pop", "fuente": "itunes"})
        with patch.object(genero.db, "fetch_all", return_value=[]), patch.object(genero.httpx, "get", return_value=respuesta):
            r = genero.adivinar("Tema", "Artista Inventado", None)
        self.assertEqual(r["genero"], "Salsa")

    def test_sin_internet_ni_datos_queda_otros(self):
        with patch.object(genero.db, "fetch_all", return_value=[]):
            r = genero.adivinar("Tema raro", "Nadie conocido", "G-1", usar_internet=False)
        self.assertEqual(r, {"genero": "Otros", "fuente": "otros"})

    def test_si_itunes_falla_queda_otros(self):
        with patch.object(genero.db, "fetch_all", return_value=[]), patch.object(
            genero.httpx, "get", side_effect=genero.httpx.ConnectError("sin red")
        ):
            self.assertEqual(genero.adivinar("Tema", "Nadie conocido", None)["genero"], "Otros")


if __name__ == "__main__":
    unittest.main()
