"""Comptes de test aux droits différents (EB-014) : python -m app.cli.seed_test_accounts

Crée deux personnes fictives, chacune avec sa fiche membre (example.test), son adresse de
connexion (alias de dev@manssuetude.com) et son rôle : Trésorier, Responsable Intégration.
Mêmes garde-fous que bootstrap_admin : refuse de tourner hors dev ou sur la base de production,
une seule transaction avec eb_api, motif écrit au journal d'audit, rejouable sans doublon.
"""

import sys

from pydantic import ValidationError

from app.modules.socle.services import BootstrapRefusedError, ensure_bootstrap_allowed, seed_test_accounts


def main() -> int:
    try:
        from app.core.config import get_settings

        settings = get_settings()
        ensure_bootstrap_allowed(settings.environment, settings.database_url)

        from app.core.database import engine
        from app.modules.socle.access_repositories import BootstrapRepository

        if engine is None:
            raise BootstrapRefusedError("Refusé : DATABASE_URL n'est pas définie.")
        with engine.begin() as connection:
            results = seed_test_accounts(BootstrapRepository(connection))
    except ValidationError:
        # Garde-fous de config.py (base de production, utilisateur postgres) : message sans l'URL.
        print("Refusé : configuration invalide (voir les garde-fous de app/core/config.py).", file=sys.stderr)
        return 2
    except BootstrapRefusedError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    for account, result in results:
        state = "créé" if result.user_created else "déjà là"
        access = "oui" if result.has_access else f"non ({result.refusal})"
        print(f"{account.login_email} : {state}, rôle {account.role_code}, accès à l'EB : {access}")
    return 0 if all(result.has_access for _, result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
