"""Jeu de données de test de la base de dev (COM-006) : python -m app.cli.seed_dev_data

Lancée à la main par Wilfried, jamais en CI. Ajoute des personnes, une commission, des séances, des
sondages et des questionnaires fictifs. Elle n'écrit que des lignes nouvelles : rien d'existant n'est
modifié ni supprimé. Rejouable : ce qui est déjà là n'est pas recréé.

DATABASE_URL (rôle eb_api) et EM_DATABASE_URL (rôle em_api) doivent viser la base de dev, et elle seule.
"""

import os
import sys

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.dev_data.seed import SeedRefusedError, ensure_dev_database, seed


def main() -> int:
    try:
        from app.core.config import get_settings

        settings = get_settings()
        if settings.environment.lower() != "development":
            raise SeedRefusedError("Refusé : ENVIRONMENT doit valoir development.")
        member_url = os.environ.get("EM_DATABASE_URL", "")
        ensure_dev_database("DATABASE_URL", settings.database_url, "eb_api")
        ensure_dev_database("EM_DATABASE_URL", member_url, "em_api")

        from app.core.database import build_engine

        bureau, member = build_engine(settings.database_url), build_engine(member_url)
        if bureau is None or member is None:
            raise SeedRefusedError("Refusé : une des deux URL est vide.")
        count = seed(bureau, member)
    except ValidationError:
        # Garde-fous de config.py : message sans l'URL.
        print("Refusé : configuration invalide (voir les garde-fous de app/core/config.py).", file=sys.stderr)
        return 2
    except SeedRefusedError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except SQLAlchemyError as exc:
        # Ni valeurs ni URL. Chaque étape est une transaction : relancer après correction.
        print(f"Échec de l'écriture ({type(exc).__name__}) : {getattr(exc, 'orig', None)}", file=sys.stderr)
        return 1

    for label, added in count.items():
        print(f"{label} : {added} ajoutées" if added else f"{label} : déjà là")
    return 0


if __name__ == "__main__":
    sys.exit(main())
