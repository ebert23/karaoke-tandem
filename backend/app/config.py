"""Configuración de la app: variables de entorno."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    cors_origins: str = "http://localhost:5173"

    # Connection string con pooler de Supabase (puerto 6543, modo
    # transacción/pgbouncer) — ver backend/db/schema.sql.
    database_url: str = ""

    # Vercel lo envía como Bearer token al ejecutar los cron jobs.
    cron_secret: str = ""

    # Opcional: habilita la búsqueda de canciones en YouTube al agregarlas.
    # Sin esta key, el buscador simplemente no se muestra en el frontend.
    youtube_api_key: str = ""

    # Spotify (importar playlists públicas con Client Credentials). El Client
    # ID es público; el secret va solo como variable de entorno en Vercel.
    spotify_client_id: str = "2496d31be4c846fc8953065407eadfbb"
    spotify_client_secret: str = ""

    # Cuentas (Supabase Auth). La URL del proyecto y la clave anon/publishable
    # son públicas: el servidor las usa solo para validar el token de sesión
    # que manda el navegador. Sin ellas, la app sigue con el ingreso por nombre.
    # Públicos por diseño (los usa también la app web).
    supabase_url: str = "https://fgryxtlphaucjqxyzjou.supabase.co"
    supabase_anon_key: str = "sb_publishable_KufsJUTRKkm-pAlsQ7NVTQ_avzsY9Z7"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
