"""Authentification et droits de l'Espace Bureau (EB-007, décision 0014).

- `get_authenticated_email` : adresse de la personne connectée. La connexion arrive avec EB-006 ;
  d'ici là, toute route protégée répond 401 `non_connecte`. Aucun contournement, même en dev.
- `get_current_user` : vérifie l'accès à l'EB (bureau.v_bureau_access) et charge les droits
  calculés par la base (bureau.v_effective_rights). Sans accès : 403 `acces_refuse`.
- `require_right` : la fonction de contrôle unique, appelée par chaque route. L'admin passe
  partout ; sinon le niveau requis est comparé au plus élevé des droits de la personne. Sans droit :
  403 `droit_insuffisant`, sans détail, même si l'écran montrait le bouton.
"""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ApiError

bearer_scheme = HTTPBearer(auto_error=False)

MODULES = (
    "socle",
    "seances",
    "integration",
    "secretariat",
    "annonces",
    "pilotage",
    "tresorerie",
    "engagement",
    "projets",
)
LEVEL_RANK = {"none": 0, "read": 1, "write": 2}


def not_connected() -> ApiError:
    return ApiError(401, "non_connecte", "Connexion requise.")


def access_refused() -> ApiError:
    return ApiError(403, "acces_refuse", "Pas d'accès à l'Espace Bureau.")


def wrong_domain() -> ApiError:
    return ApiError(403, "adresse_non_manssuetude", "Utilise ton adresse Manssuétude.")


def right_missing() -> ApiError:
    return ApiError(403, "droit_insuffisant", "Action non autorisée.")


@dataclass(frozen=True)
class Right:
    """Une ligne de bureau.v_effective_rights. commission_id vide = toutes les commissions."""

    module: str
    part: str
    level: str
    commission_id: UUID | None = None


@dataclass(frozen=True)
class CurrentUser:
    """Personne du Bureau connectée, avec ses droits calculés par la base."""

    user_id: UUID
    email: str
    is_admin: bool
    rights: tuple[Right, ...] = ()

    def level_for(self, module: str, part: str, commission_id: UUID | None = None) -> str:
        """Niveau le plus élevé sur la partie. Un droit limité à une commission ne compte que pour elle."""
        if self.is_admin:
            return "write"
        levels = [
            right.level
            for right in self.rights
            if right.module == module
            and right.part == part
            and (right.commission_id is None or right.commission_id == commission_id)
        ]
        return max(levels, key=LEVEL_RANK.__getitem__, default="none")

    def has_right(self, module: str, part: str, level: str, commission_id: UUID | None = None) -> bool:
        return LEVEL_RANK[self.level_for(module, part, commission_id)] >= LEVEL_RANK[level]


def get_authenticated_email(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """Adresse @manssuetude.com de la personne connectée.

    EB-006 (connexion par code mail, puis Google) remplacera ce corps par la vérification de la
    session. Tant qu'il n'existe pas, personne n'est connecté.
    """
    raise not_connected()


def _load_current_user(email: str = Depends(get_authenticated_email), db: Session = Depends(get_db)) -> CurrentUser:
    # Import ici : le module socle importe core.security, l'inverse se fait à l'appel.
    from app.modules.socle.repositories import AccessRepository
    from app.modules.socle.services import load_current_user

    return load_current_user(AccessRepository(db), email)


def get_current_user(user: CurrentUser = Depends(_load_current_user)) -> CurrentUser:
    """Personne connectée qui a accès à l'EB. À remplacer dans les tests (dependency_overrides)."""
    return user


def require_right(
    module: str, part: str, level: str, commission_param: str | None = None
) -> Callable[..., CurrentUser]:
    """Fabrique la dépendance qui exige `level` ('read' ou 'write') sur `module.part`.

    `commission_param` : nom du paramètre de chemin qui porte la commission visée. Un droit limité
    à une commission (responsable de commission) ne vaut alors que pour elle. Sans ce paramètre,
    seuls les droits valables pour toutes les commissions comptent.

    Usage : `user: CurrentUser = Depends(require_right("tresorerie", "operations", "write"))`.
    La RLS en base reste une seconde protection : l'API vérifie toujours le droit elle-même.
    """
    if module not in MODULES:
        raise ValueError(f"Module inconnu : {module}")
    if level not in ("read", "write"):
        raise ValueError(f"Niveau inconnu : {level}")

    def dependency(request: Request, user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        commission_id: UUID | None = None
        if commission_param is not None:
            try:
                commission_id = UUID(str(request.path_params[commission_param]))
            except (KeyError, ValueError) as exc:
                raise right_missing() from exc
        if not user.has_right(module, part, level, commission_id):
            raise right_missing()
        return user

    return dependency
