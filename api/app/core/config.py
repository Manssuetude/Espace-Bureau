"""Configuration lue dans les variables d'environnement. Aucune valeur secrète par défaut.

Garde-fous vérifiés au démarrage (l'API refuse de démarrer, sans jamais afficher l'URL) :
- en développement, DATABASE_URL ne vise jamais le projet Supabase de production ;
- DATABASE_URL ne se connecte jamais avec l'utilisateur postgres : l'API EB utilise eb_api
  (décision 0012).
"""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

# Référence du projet Supabase de production (espace-membre). Ce n'est pas un secret.
PRODUCTION_PROJECT_REF = "rbfjefhqlmujqxcogufu"
# Espace Membre en production, quand EM_BASE_URL est vide.
EM_PRODUCTION_URL = "https://membres.manssuetude.com"


class Settings(BaseSettings):
    # hide_input_in_errors : une erreur de configuration ne recopie jamais les valeurs (mot de passe de la base).
    # env_ignore_empty : une variable laissée vide, comme dans .env.example, garde la valeur par défaut.
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore", hide_input_in_errors=True)

    environment: str = "development"
    database_url: str = ""
    google_client_id: str = ""
    google_allowed_domain: str = "manssuetude.com"
    google_service_account_json: str = ""
    resend_api_key: str = ""
    resend_from_email: str = ""
    # Hors production : seuls domaines qui reçoivent des mails (EB-018). Vide : manssuetude.com, resend.dev.
    email_allowed_domains: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    cron_secret: str = ""
    # Appels du serveur du site public (EB-044). Vide : la route est fermée.
    website_api_secret: str = ""
    # Connexion par code (EB-006). AUTH_SECRET : clé des empreintes des codes et des adresses,
    # différente pour chaque environnement. Vide : la connexion est indisponible (503).
    auth_secret: str = ""
    # Cookie de session Secure. false seulement en local en http (Safari refuse Secure sur localhost).
    session_cookie_secure: bool = True
    # Adresse qui reçoit l'alerte quand une tâche planifiée échoue (COM-015). Vide : aucune alerte.
    alert_email: str = ""
    # Notifications des appareils (EB-016). Vides : l'activation et l'envoi répondent 503.
    vapid_private_key: str = ""
    vapid_subject: str = ""
    # Adresse de l'Espace Membre, pour les liens des mails aux membres (EB-023). Vide : la production.
    em_base_url: str = ""
    # Vide sur Vercel (même adresse pour le front et l'API). En local seulement : http://localhost:5173.
    cors_origins: str = ""
    timezone: str = "Europe/Paris"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def refuse_dangerous_database_url(self) -> "Settings":
        if not self.database_url:
            return self
        if self.environment.lower() == "development" and PRODUCTION_PROJECT_REF in self.database_url.lower():
            raise ValueError(
                "Démarrage refusé : ENVIRONMENT=development et DATABASE_URL vise le projet Supabase de production."
            )
        try:
            username = make_url(self.database_url).username or ""
        except Exception as exc:  # noqa: BLE001 : le message ne doit jamais contenir l'URL
            raise ValueError("Démarrage refusé : DATABASE_URL n'est pas une URL de base valide.") from exc
        if username.lower() == "postgres" or username.lower().startswith("postgres."):
            raise ValueError("Démarrage refusé : l'API EB se connecte avec eb_api, jamais avec l'utilisateur postgres.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


def member_url(path: str = "") -> str:
    """Adresse d'une page de l'Espace Membre."""
    return f"{(get_settings().em_base_url or EM_PRODUCTION_URL).rstrip('/')}{path}"
