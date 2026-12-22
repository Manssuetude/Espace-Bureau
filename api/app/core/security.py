"""Authentification et droits. Dépendances FastAPI, non câblées sur les routes pour l'instant.

Connexion prévue : Google, jeton d'identité vérifié côté API, domaine @manssuetude.com, compte
relié à une fiche membre du schéma public (Espace Membre). Aucun jeton Supabase.
"""

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    """Utilisateur du Bureau connecté : identifiant, mail, habilitations par module."""


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    """Vérifie le jeton d'identité Google (domaine manssuetude.com) et charge l'habilitation.

    À implémenter avec la connexion (T-006 côté ancien backlog, cf. EB-xxx du Google Sheet).
    """
    raise NotImplementedError("Connexion Google non encore implémentée")


def require_right(module: str, partie: str, niveau: str) -> Callable[[CurrentUser], None]:
    """Fabrique une dépendance qui vérifie le droit `niveau` ('lecture' ou 'modification')
    sur la partie `partie` du module `module`, pour l'utilisateur courant.

    Usage prévu : `current_user: CurrentUser = Depends(require_right("socle", "acces", "modification"))`.
    La RLS en base est une seconde protection : l'API revérifie toujours les droits elle-même.
    """

    def dependency(current_user: CurrentUser = Depends(get_current_user)) -> None:
        raise NotImplementedError("Contrôle des droits non encore implémenté")

    return dependency
