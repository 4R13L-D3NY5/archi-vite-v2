"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for archi-vite-v2 backend."""

    app_name: str = "archi-vite-v2"
    database_url: str = (
        "postgresql+psycopg://archivite:archivite_dev_secret@localhost:5436/archivite_v2"
    )
    redis_url: str = "redis://localhost:6379/0"
    storage_provider: str = "local"
    storage_base_path: str = "./media"
    s3_endpoint_url: str | None = None
    s3_bucket: str = "archivite-v2"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "us-east-1"
    encryption_key: str = "dev-insecure-encryption-key-change-me"
    ocr_provider: str = "auto"  # auto | gemma4 | tesseract
    ai_provider: str = "local"  # local | ollama | gemini | openai
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_vision_model: str = "gemma4:e4b"
    ollama_chat_model: str = "gemma4:e4b"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    google_sso_client_id: str | None = None
    google_sso_client_secret: str | None = None
    microsoft_sso_client_id: str | None = None
    microsoft_sso_client_secret: str | None = None
    jwt_secret_key: str = "dev-insecure-change-me-in-production-min-32-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
