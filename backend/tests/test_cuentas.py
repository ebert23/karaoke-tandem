"""Pruebas de las cuentas (Supabase Auth) sin red ni base."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import _stubs  # noqa: E402

_stubs.instalar()

from app import auth  # noqa: E402
from app.services import grupos, usuarios  # noqa: E402

CUENTA = {"uid": "auth-1", "email": "ana@correo.com", "nombre": "Ana Pérez"}


def fila(id_, nombre, auth_uid=""):
    return {"id": id_, "nombre": nombre, "foto": "", "puntos_totales": 5, "sesiones_jugadas": 1, "auth_uid": auth_uid}


class IngresoPorNombreTest(unittest.TestCase):
    def test_nombre_con_cuenta_exige_sesion(self):
        with patch.object(usuarios.db, "fetch_one", return_value=fila("U1", "Ana", "auth-1")), patch.object(
            auth, "uid_actual", return_value=""
        ):
            with self.assertRaises(usuarios.NombreConCuenta):
                usuarios.get_or_create("G", "ana", verificar_cuenta=True)
            # Los usos internos (participantes, ranking) siguen buscando por nombre.
            self.assertEqual(usuarios.get_or_create("G", "ana")["id"], "U1")

    def test_con_la_sesion_de_esa_cuenta_entra(self):
        with patch.object(usuarios.db, "fetch_one", return_value=fila("U1", "Ana", "auth-1")), patch.object(
            auth, "uid_actual", return_value="auth-1"
        ):
            self.assertTrue(usuarios.get_or_create("G", "Ana", verificar_cuenta=True)["con_cuenta"])


class EntrarConCuentaTest(unittest.TestCase):
    def test_sin_sesion(self):
        with patch.object(auth, "cuenta_actual", return_value=None):
            with self.assertRaises(PermissionError):
                usuarios.entrar_con_cuenta("G")

    def test_ya_ligada(self):
        with patch.object(auth, "cuenta_actual", return_value=CUENTA), patch.object(
            usuarios.db, "fetch_one", return_value=fila("U1", "Ana", "auth-1")
        ):
            self.assertEqual(usuarios.entrar_con_cuenta("G")["id"], "U1")

    def test_liga_el_usuario_que_venia_usando(self):
        consultas = [None, fila("U7", "Ana")]
        with patch.object(auth, "cuenta_actual", return_value=CUENTA), patch.object(
            usuarios.db, "fetch_one", side_effect=consultas
        ), patch.object(usuarios.db, "execute") as ex:
            u = usuarios.entrar_con_cuenta("G", id_usuario_actual="U7")
        self.assertEqual((u["id"], u["puntos_totales"], u["con_cuenta"]), ("U7", 5, True))
        self.assertIn("UPDATE usuarios SET auth_uid", ex.call_args.args[0])

    def test_no_liga_un_usuario_que_ya_es_de_otra_cuenta(self):
        consultas = [None, fila("U7", "Ana", "otra")]
        with patch.object(auth, "cuenta_actual", return_value=CUENTA), patch.object(
            usuarios.db, "fetch_one", side_effect=consultas
        ), patch.object(usuarios.db, "fetch_all", return_value=[{"nombre": "Ana Pérez"}]), patch.object(
            usuarios.db, "execute"
        ) as ex:
            u = usuarios.entrar_con_cuenta("G", id_usuario_actual="U7")
        self.assertNotEqual(u["id"], "U7")
        self.assertEqual(u["nombre"], "Ana Pérez 2")
        self.assertIn("INSERT INTO usuarios", ex.call_args.args[0])


class AdminTest(unittest.TestCase):
    grupo = {"id": "G", "admins": ["U1"]}

    def test_admin_sin_cuenta_sigue_como_antes(self):
        with patch.object(usuarios.db, "fetch_one", return_value=fila("U1", "Ana")), patch.object(
            auth, "uid_actual", return_value=""
        ):
            self.assertTrue(grupos.es_admin(self.grupo, "U1"))

    def test_admin_con_cuenta_exige_su_sesion(self):
        with patch.object(usuarios.db, "fetch_one", return_value=fila("U1", "Ana", "auth-1")):
            with patch.object(auth, "uid_actual", return_value=""):
                self.assertFalse(grupos.es_admin(self.grupo, "U1"))
            with patch.object(auth, "uid_actual", return_value="auth-2"):
                self.assertFalse(grupos.es_admin(self.grupo, "U1"))
            with patch.object(auth, "uid_actual", return_value="auth-1"):
                self.assertTrue(grupos.es_admin(self.grupo, "U1"))

    def test_no_admin(self):
        self.assertFalse(grupos.es_admin(self.grupo, "U2"))


if __name__ == "__main__":
    unittest.main()


class SinEmailTest(unittest.TestCase):
    """Cuentas de Spotify que llegan sin email."""

    def test_nombre_del_proveedor(self):
        self.assertEqual(auth.nombre_de({"name": "  Juan   Carlos "}), "Juan Carlos")
        self.assertEqual(auth.nombre_de({"full_name": "", "preferred_username": "jc23"}), "jc23")
        self.assertEqual(auth.nombre_de({}), "")

    def test_crea_usuario_con_el_nombre_de_spotify(self):
        cuenta = {"uid": "sp-1", "email": "", "nombre": "Juan Carlos"}
        with patch.object(auth, "cuenta_actual", return_value=cuenta), patch.object(
            usuarios.db, "fetch_one", return_value=None
        ), patch.object(usuarios.db, "fetch_all", return_value=[]), patch.object(usuarios.db, "execute"):
            u = usuarios.entrar_con_cuenta("G")
        self.assertEqual(u["nombre"], "Juan Carlos")

    def test_sin_email_ni_nombre_queda_cantante(self):
        cuenta = {"uid": "sp-2", "email": "", "nombre": ""}
        with patch.object(auth, "cuenta_actual", return_value=cuenta), patch.object(
            usuarios.db, "fetch_one", return_value=None
        ), patch.object(usuarios.db, "fetch_all", return_value=[]), patch.object(usuarios.db, "execute"):
            u = usuarios.entrar_con_cuenta("G")
        self.assertEqual(u["nombre"], "Cantante")
