"""Modèle unique des mails de l'EB (EB-018) : logo, orange et gris de l'association.

Un mail est une suite de blocs. Chaque bloc donne à la fois sa version texte et sa version HTML, et
échappe lui-même ce qu'il affiche : un module n'écrit jamais de HTML. Les styles sont dans les balises
et la mise en page en tableau, seules formes lues par toutes les messageries.
"""

from base64 import b64encode
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Protocol

SENDER = "Manssuétude"
ORANGE = "#D66B1E"  # RGB 214, 107, 30
GREY = "#5A5A5A"  # RGB 90, 90, 90
FONT = "font-family:Arial,Helvetica,sans-serif"
FOOTER = "Message automatique : merci de ne pas y répondre."
# Joint à chaque mail et affiché par `cid:` : aucune image à charger depuis un site.
LOGO_ID = "logo-manssuetude"
LOGO = b64encode(Path(__file__).with_name("logo_mail.png").read_bytes()).decode()


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    text: str
    html: str


class Block(Protocol):
    def as_text(self) -> str: ...

    def as_html(self) -> str: ...


@dataclass(frozen=True)
class Paragraph:
    content: str

    def as_text(self) -> str:
        return self.content

    def as_html(self) -> str:
        return f'<p style="margin:0 0 16px;white-space:pre-line">{escape(self.content)}</p>'


@dataclass(frozen=True)
class Code:
    """Code à recopier, en grand."""

    value: str

    def as_text(self) -> str:
        return self.value

    def as_html(self) -> str:
        style = f"margin:0 0 16px;font-size:28px;font-weight:bold;letter-spacing:6px;color:{ORANGE}"
        return f'<p style="{style}">{escape(self.value)}</p>'


@dataclass(frozen=True)
class Quote:
    """Texte saisi par une personne, par exemple une raison."""

    label: str
    content: str

    def as_text(self) -> str:
        return f"{self.label} : {self.content}"

    def as_html(self) -> str:
        style = f"margin:0 0 16px;padding:8px 16px;border-left:4px solid {ORANGE};white-space:pre-line"
        return f'<p style="{style}"><strong>{escape(self.label)} :</strong> {escape(self.content)}</p>'


@dataclass(frozen=True)
class Button:
    label: str
    url: str

    def as_text(self) -> str:
        return f"{self.label} : {self.url}"

    def as_html(self) -> str:
        # Blanc sur l'orange : lisible en gras à partir de 19 px (contraste de grand texte).
        style = (
            f"display:inline-block;padding:12px 24px;border-radius:6px;background:{ORANGE};"
            "color:#FFFFFF;font-size:19px;font-weight:bold;text-decoration:none"
        )
        return f'<p style="margin:24px 0"><a href="{escape(self.url)}" style="{style}">{escape(self.label)}</a></p>'


@dataclass(frozen=True)
class LinkList:
    label: str
    links: list[tuple[str, str]]

    def as_text(self) -> str:
        return "\n".join([f"{self.label} :", *(f"- {title} : {url}" for title, url in self.links)])

    def as_html(self) -> str:
        items = "".join(
            f'<br><a href="{escape(url)}" style="color:{ORANGE}">{escape(title)}</a>' for title, url in self.links
        )
        return f'<p style="margin:0 0 16px"><strong>{escape(self.label)} :</strong>{items}</p>'


def greeting(name: str | None) -> Paragraph:
    return Paragraph(f"Bonjour {name}," if name else "Bonjour,")


def compose(to: str, subject: str, title: str, blocks: list[Block]) -> Mail:
    """Le sujet tient sur une ligne, même si un titre saisi contient un retour à la ligne."""
    text = "\n\n".join(block.as_text() for block in blocks) + f"\n\n{SENDER}\n{FOOTER}\n"
    return Mail(to, " ".join(subject.split()), text, _page(title, "".join(block.as_html() for block in blocks)))


def _page(title: str, content: str) -> str:
    return (
        '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"></head>'
        '<body style="margin:0;padding:0;background:#F5F5F5">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F5F5F5">'
        '<tr><td align="center" style="padding:24px 12px">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="max-width:600px;background:#FFFFFF;border-top:4px solid {ORANGE}">'
        '<tr><td align="center" style="padding:24px 24px 0">'
        f'<img src="cid:{LOGO_ID}" width="72" height="72" alt="{SENDER}" '
        f'style="display:block;border:0;{FONT};font-size:14px;font-weight:bold;color:{ORANGE}"></td></tr>'
        f'<tr><td style="padding:16px 32px 24px;{FONT};font-size:16px;line-height:1.5;color:{GREY}">'
        f'<h1 style="margin:0 0 16px;font-size:22px;line-height:1.3;color:{ORANGE}">{escape(title)}</h1>'
        f"{content}</td></tr>"
        f'<tr><td style="padding:16px 32px;border-top:1px solid #E5E5E5;{FONT};font-size:13px;color:{GREY}">'
        f"<strong>{SENDER}</strong><br>{FOOTER}</td></tr>"
        "</table></td></tr></table></body></html>"
    )
