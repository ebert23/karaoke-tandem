"""Stubs para correr las pruebas unitarias sin las dependencias del backend
instaladas (psycopg, httpx). Con requirements.txt instalado no hacen nada:
cada uno solo se pone si el módulo real no se puede importar."""
import sys
import types


def instalar() -> None:
    try:
        import httpx  # noqa: F401
    except ImportError:
        httpx = types.ModuleType("httpx")

        class HTTPError(Exception):
            pass

        class ConnectError(HTTPError):
            pass

        httpx.HTTPError = HTTPError
        httpx.ConnectError = ConnectError
        httpx.Response = object
        httpx.post = lambda *a, **k: (_ for _ in ()).throw(ConnectError("sin httpx"))
        httpx.get = lambda *a, **k: (_ for _ in ()).throw(ConnectError("sin httpx"))
        sys.modules["httpx"] = httpx

    try:
        from app import config  # noqa: F401
    except ImportError:
        cfg = types.ModuleType("app.config")
        cfg.settings = types.SimpleNamespace(
            youtube_api_key="", spotify_client_id="cliente", spotify_client_secret="", database_url=""
        )
        sys.modules["app.config"] = cfg
        import app

        app.config = cfg

    try:
        from app import db  # noqa: F401
    except ImportError:
        stub = types.ModuleType("app.db")
        for nombre in ("fetch_all", "fetch_one", "execute", "execute_many"):
            setattr(stub, nombre, lambda *a, **k: None)
        sys.modules["app.db"] = stub
        import app

        app.db = stub
