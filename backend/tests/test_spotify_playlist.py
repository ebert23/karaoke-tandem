"""Pruebas de la lectura de playlists de Spotify (sin red)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import _stubs  # noqa: E402

_stubs.instalar()

try:
    from app import spotify_client  # noqa: E402
except ImportError:
    spotify_client = None


def _resp(status, cuerpo):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = cuerpo
    return r


@unittest.skipIf(spotify_client is None, "faltan dependencias del backend")
class PlaylistTest(unittest.TestCase):
    def test_id_desde_link(self):
        pid = "33O3drVgUXtuzD70nfTIrl"
        self.assertEqual(spotify_client.id_de_playlist(f"https://open.spotify.com/playlist/{pid}?si=abc"), pid)
        self.assertEqual(spotify_client.id_de_playlist(f"spotify:playlist:{pid}"), pid)
        self.assertEqual(spotify_client.id_de_playlist(pid), pid)
        with self.assertRaises(spotify_client.ErrorSpotify):
            spotify_client.id_de_playlist("https://open.spotify.com/track/xyz")

    def test_lee_canciones_en_item_o_track(self):
        respuestas = [
            _resp(200, {"name": "Juan Carlos"}),
            _resp(200, {"items": [
                {"item": {"type": "track", "name": "Tusa", "artists": [{"name": "KAROL G"}], "album": {"images": []}}},
                {"track": {"type": "episode", "name": "Podcast"}},
                {"track": {"name": "Querida", "artists": [{"name": "Juan Gabriel"}], "album": {"images": [{"url": "a"}, {"url": "b"}]}}},
            ], "next": None}),
        ]
        with patch.object(spotify_client, "_token_app", return_value="t"), patch.object(
            spotify_client.httpx, "get", side_effect=respuestas
        ):
            r = spotify_client.leer_playlist("33O3drVgUXtuzD70nfTIrl")
        self.assertEqual(r["nombre"], "Juan Carlos")
        self.assertEqual([(c["titulo"], c["artista"], c["imagen"]) for c in r["canciones"]],
                         [("Tusa", "KAROL G", ""), ("Querida", "Juan Gabriel", "b")])

    def test_privada_o_inexistente(self):
        with patch.object(spotify_client, "_token_app", return_value="t"), patch.object(
            spotify_client.httpx, "get", return_value=_resp(404, {})
        ):
            with self.assertRaises(spotify_client.ErrorSpotify):
                spotify_client.leer_playlist("33O3drVgUXtuzD70nfTIrl")

    def test_sin_secret(self):
        with patch.object(spotify_client.settings, "spotify_client_secret", ""):
            spotify_client._token["valor"] = ""
            with self.assertRaises(spotify_client.SinConfigurar):
                spotify_client._token_app()


if __name__ == "__main__":
    unittest.main()
