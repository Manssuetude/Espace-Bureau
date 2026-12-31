"""Compte admin de dev : python -m app.cli.bootstrap_admin <adresse @manssuetude.com>

En dev : dev@manssuetude.com (README, section « Environnements »). Aucune adresse n'est écrite
dans le code.

Refuse de tourner si ENVIRONMENT n'est pas development ou si DATABASE_URL vise la base de
production. Dans une seule transaction, avec le rôle eb_api :
- crée si besoin une fiche membre fictive (prénom « Compte », nom « Dev », actif, membre) ;
- la relie à l'adresse dans bureau.google_accounts ;
- lui attribue le rôle admin, avec un motif écrit au journal d'audit.
Rejouable sans doublon.
"""

import argparse
import sys

from pydantic import ValidationError

from app.modules.socle.services import BootstrapRefusedError, bootstrap_dev_admin, ensure_bootstrap_allowed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli.bootstrap_admin", description=__doc__.splitlines()[0])
    parser.add_argument("email", help="adresse @manssuetude.com du compte admin de dev")
    args = parser.parse_args(argv)

    try:
        from app.core.config import get_settings

        settings = get_settings()
        ensure_bootstrap_allowed(settings.environment, settings.database_url)

        from app.core.database import engine
        from app.modules.socle.access_repositories import BootstrapRepository

        if engine is None:
            raise BootstrapRefusedError("Refusé : DATABASE_URL n'est pas définie.")
        with engine.begin() as connection:
            result = bootstrap_dev_admin(BootstrapRepository(connection), args.email)
    except ValidationError:
        # Garde-fous de config.py (base de production, utilisateur postgres) : message sans l'URL.
        print("Refusé : configuration invalide (voir les garde-fous de app/core/config.py).", file=sys.stderr)
        return 2
    except BootstrapRefusedError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    def state(done: bool, yes: str, no: str) -> str:
        return yes if done else no

    print(f"Fiche membre : {state(result.user_created, 'créée', 'déjà là')} ({result.user_id})")
    print(f"Compte relié : {state(result.account_linked, 'oui', 'déjà relié')}")
    print(f"Rôle admin : {state(result.role_assigned, 'attribué', 'déjà attribué')}")
    print(f"Accès à l'EB : {state(result.has_access, 'oui', f'non ({result.refusal})')}")
    return 0 if result.has_access else 1


if __name__ == "__main__":
    sys.exit(main())
