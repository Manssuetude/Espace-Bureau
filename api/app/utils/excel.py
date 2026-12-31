"""Fichiers Excel des exports. Une cellule de texte reste du texte : jamais de formule."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from io import BytesIO

from fastapi import Response
from openpyxl import Workbook
from openpyxl.styles import Font

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass(frozen=True)
class Sheet:
    title: str
    # Titre et largeur de chaque colonne.
    columns: Sequence[tuple[str, int]]
    rows: Iterable[Sequence[str | date | None]]


def build_workbook(sheets: Iterable[Sheet]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for source in sheets:
        sheet = book.create_sheet(source.title)
        sheet.append([title for title, _ in source.columns])
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for column, (_, width) in zip(sheet.columns, source.columns, strict=True):
            sheet.column_dimensions[column[0].column_letter].width = width
        for number, values in enumerate(source.rows, start=2):
            for column, value in enumerate(values, start=1):
                if value is None:
                    continue
                cell = sheet.cell(row=number, column=column)
                cell.value = value
                if isinstance(value, str):
                    # Un nom qui commence par « = » ne devient pas une formule.
                    cell.data_type = "s"
                else:
                    cell.number_format = "DD/MM/YYYY"
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def excel_response(content: bytes, filename: str) -> Response:
    return Response(
        content,
        media_type=MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )
