"""Export Excel de la liste des membres (EB-020), sans aucune coordonnée."""

from collections.abc import Iterable
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from app.modules.secretariat.membres_repositories import MemberRow
from app.modules.socle.scheduling import paris_day

HEADERS = ("Nom", "Prénom", "Statut", "Commissions", "Administrateur", "Membre depuis")
WIDTHS = (24, 24, 12, 50, 16, 16)
STATUS = {"active": "Actif", "suspended": "Suspendu"}
ROLES = {"leader": " (responsable)", "vice": " (vice-responsable)"}


def _write_text(sheet: Worksheet, row: int, column: int, value: str) -> None:
    """Toujours du texte : un nom qui commence par « = » ne devient pas une formule."""
    cell = sheet.cell(row=row, column=column)
    cell.value = value
    cell.data_type = "s"


def members_workbook(members: Iterable[MemberRow]) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Membres"
    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for column, width in zip(sheet.columns, WIDTHS, strict=True):
        sheet.column_dimensions[column[0].column_letter].width = width
    for number, member in enumerate(members, start=2):
        commissions = ", ".join(item["name"] + ROLES.get(item["role"], "") for item in member.commissions)
        values = (
            member.last_name,
            member.first_name,
            STATUS.get(member.status, member.status),
            commissions,
            "Oui" if member.is_admin else "Non",
        )
        for column, value in enumerate(values, start=1):
            _write_text(sheet, number, column, value)
        if member.member_since:
            cell = sheet.cell(row=number, column=len(values) + 1, value=paris_day(member.member_since))
            cell.number_format = "DD/MM/YYYY"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    output = BytesIO()
    book.save(output)
    return output.getvalue()
