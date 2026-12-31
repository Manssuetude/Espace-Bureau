"""Export Excel de la liste des membres (EB-020), sans aucune coordonnée."""

from collections.abc import Iterable

from app.modules.secretariat.membres_repositories import MemberRow
from app.modules.socle.scheduling import paris_day
from app.utils.excel import Sheet, build_workbook

COLUMNS = (
    ("Nom", 24),
    ("Prénom", 24),
    ("Statut", 12),
    ("Commissions", 50),
    ("Administrateur", 16),
    ("Membre depuis", 16),
)
STATUS = {"active": "Actif", "suspended": "Suspendu"}
ROLES = {"leader": " (responsable)", "vice": " (vice-responsable)"}


def members_workbook(members: Iterable[MemberRow]) -> bytes:
    rows = (
        (
            member.last_name,
            member.first_name,
            STATUS.get(member.status, member.status),
            ", ".join(item["name"] + ROLES.get(item["role"], "") for item in member.commissions),
            "Oui" if member.is_admin else "Non",
            paris_day(member.member_since) if member.member_since else None,
        )
        for member in members
    )
    return build_workbook([Sheet("Membres", COLUMNS, rows)])
