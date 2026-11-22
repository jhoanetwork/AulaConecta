from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "local"
    database_url: str = "postgresql+psycopg://aulaconecta:aulaconecta@localhost:5432/aulaconecta"
    jwt_secret: str = "cambia-esto-en-local-no-usar-en-azure"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 8
    cookie_name: str = "aulaconecta_session"
    cookie_secure: bool = False

    # Adjuntos: si STORAGE_ACCOUNT_URL está vacío se guardan en disco local.
    storage_account_url: str = ""
    storage_container: str = "adjuntos"
    local_upload_dir: Path = Path(__file__).resolve().parent.parent / "uploads"
    max_upload_mb: int = 10
    allowed_mime_types: tuple[str, ...] = (
        "application/pdf",
        "image/png",
        "image/jpeg",
        "text/plain",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
    )

    applicationinsights_connection_string: str = ""

    # Capa generativa opcional de AulaBot. Sin API key, AulaBot usa solo el NLP local.
    llm_provider: str = "gemini"  # gemini | anthropic
    llm_enabled: bool = True
    llm_model: str = ""  # vacío = modelo por defecto del proveedor
    # Modelos de respaldo (separados por coma) si el principal está saturado (503) o falla (5xx).
    llm_fallback_models: str = "gemini-flash-lite-latest"
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    llm_max_calls_per_hour: int = 20
    login_rate_limit_per_minute: int = 5
    static_dir: Path = Path(__file__).resolve().parent / "static"

    @property
    def is_production_like(self) -> bool:
        return self.environment in {"dev", "prod"}


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.is_production_like and settings.jwt_secret.startswith("cambia-esto"):
        raise RuntimeError("JWT_SECRET no está configurado (debe venir de Key Vault).")
    return settings
