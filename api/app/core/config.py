"""Configuration lue dans les variables d'environnement. Aucune valeur secrète par défaut."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = ""
    google_client_id: str = ""
    google_allowed_domain: str = "manssuetude.com"
    google_service_account_json: str = ""
    resend_api_key: str = ""
    resend_from_email: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    cron_secret: str = ""
    web_base_url: str = "http://localhost:3000"
    cors_origins: str = "http://localhost:5173"
    timezone: str = "Europe/Paris"


@lru_cache
def get_settings() -> Settings:
    return Settings()
