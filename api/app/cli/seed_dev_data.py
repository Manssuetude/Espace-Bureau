"""Données de test de la base de dev (COM-006, EB-014), en une seule commande : python -m app.cli.seed_dev_data

Lancée à la main, jamais en CI. Ajoute les comptes de test aux rôles différents, puis des personnes, une
commission, des séances, des sondages et des questionnaires fictifs. Rejouable : ce qui est déjà là n'est pas
recréé, et les séances fictives « à venir » sont replacées dans le futur. Rien d'autre n'est modifié, ni supprimé.

DATABASE_URL (rôle eb_api) et EM_DATABASE_URL (rôle em_api), lues dans l'environnement ou api/.env,
doivent viser la base de dev, et elle seule.
"""

import sys

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.exc import SQLAlchemyError

from app.dev_data.seed import SeedRefusedError, ensure_dev_database, seed
from app.modules.socle.access_repositories import BootstrapRepository
from app.modules.socle.services import BootstrapRefusedError, seed_test_accounts


class MemberDatabase(BaseSettings):
    """Hors de app/core/config.py : l'API ne connaît jamais l'URL du rôle de l'Espace Membre."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    em_database_url: str = ""


def main() -> int:
    try:
        from app.core.config import get_settings

        settings = get_settings()
        if settings.environment.lower() != "development":
            raise SeedRefusedError("Refusé : ENVIRONMENT doit valoir development.")
        member_url = MemberDatabase().em_database_url
        ensure_dev_database("DATABASE_URL", settings.database_url, "eb_api")
        ensure_dev_database("EM_DATABASE_URL", member_url, "em_api")

        from app.core.database import build_engine

        bureau, member = build_engine(settings.database_url), build_engine(member_url)
        if bureau is None or member is None:
            raise SeedRefusedError("Refusé : une des deux URL est vide.")
        with bureau.begin() as connection:
            accounts = seed_test_accounts(BootstrapRepository(connection))
        result = seed(bureau, member)
    except ValidationError:
        # Garde-fous de config.py : message sans l'URL.
        print("Refusé : configuration invalide (voir les garde-fous de app/core/config.py).", file=sys.stderr)
        return 2
    except (SeedRefusedError, BootstrapRefusedError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except SQLAlchemyError as exc:
        # Ni valeurs ni URL. Chaque étape est une transaction : relancer après correction.
        print(f"Échec de l'écriture ({type(exc).__name__}) : {getattr(exc, 'orig', None)}", file=sys.stderr)
        return 1

    for account, state in accounts:
        access = "oui" if state.has_access else f"non ({state.refusal})"
        print(f"{account.login_email} : {'créé' if state.user_created else 'déjà là'}, accès à l'EB : {access}")
    for label, added in result.added.items():
        print(f"{label} : {added} ajoutées" if added else f"{label} : déjà là")
    print(f"séances à venir replacées dans le futur : {result.moved_sessions}")
    return 0 if all(state.has_access for _, state in accounts) else 1


if __name__ == "__main__":
    sys.exit(main())
