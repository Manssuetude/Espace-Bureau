"""Types de paramètres (EB-015) : chacun contrôle, nettoie et affiche sa valeur."""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

DRIVE_HOSTS = ("drive.google.com", "docs.google.com")
# Champs d'un modèle de mail, écrits entre crochets et remplis à l'envoi (EB-041).
FIRST_NAME, MEMBER_LINK = "[prénom]", "[lien Espace Membre]"


class InvalidValueError(ValueError):
    """Le message s'affiche tel quel, après le libellé du paramètre."""


@dataclass(frozen=True)
class Integer:
    min: int
    max: int
    type: str = field(default="integer", init=False)

    def check(self, value: Any) -> int:
        # bool est un int en Python : true n'est pas un nombre.
        if isinstance(value, bool) or not isinstance(value, int) or not self.min <= value <= self.max:
            raise InvalidValueError(f"un nombre entier de {self.min} à {self.max} est attendu.")
        return value

    def show(self, value: Any) -> str:
        return str(value)


def show_euros(cents: int) -> str:
    """12345 devient « 123,45 € », avec des entiers seulement."""
    units, rest = divmod(cents, 100)
    return f"{units:,}".replace(",", " ") + f",{rest:02} €"


@dataclass(frozen=True)
class Amount:
    """Montant en centimes entiers. Pour un calcul : `from_stripe_cents` donne le Decimal en euros."""

    min: int
    max: int
    type: str = field(default="amount", init=False)

    def check(self, value: Any) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or not self.min <= value <= self.max:
            raise InvalidValueError(f"un montant de {show_euros(self.min)} à {show_euros(self.max)} est attendu.")
        return value

    def show(self, value: Any) -> str:
        return show_euros(value) if isinstance(value, int) else str(value)


@dataclass(frozen=True)
class Text:
    max_length: int
    type: str = field(default="text", init=False)

    def check(self, value: Any) -> str:
        if not isinstance(value, str):
            raise InvalidValueError("un texte est attendu.")
        cleaned = value.replace("\r\n", "\n").strip()
        if not 1 <= len(cleaned) <= self.max_length:
            raise InvalidValueError(f"un texte de 1 à {self.max_length} caractères est attendu.")
        # Caractères de contrôle et demi-codes Unicode : refusés par jsonb.
        if any(char != "\n" and unicodedata.category(char) in ("Cc", "Cs") for char in cleaned):
            raise InvalidValueError("ce texte contient un caractère invisible non autorisé.")
        return cleaned

    def show(self, value: Any) -> str:
        return str(value)


@dataclass(frozen=True)
class Flag:
    type: str = field(default="flag", init=False)

    def check(self, value: Any) -> bool:
        if not isinstance(value, bool):
            raise InvalidValueError("oui ou non est attendu.")
        return value

    def show(self, value: Any) -> str:
        return "Oui" if value is True else "Non"


@dataclass(frozen=True)
class Choice:
    options: Mapping[str, str]
    type: str = field(default="choice", init=False)

    def check(self, value: Any) -> str:
        if not isinstance(value, str) or value not in self.options:
            raise InvalidValueError("choisis une des valeurs proposées.")
        return value

    def show(self, value: Any) -> str:
        return self.options.get(str(value), str(value))


def _new_code(label: str, taken: set[str]) -> str:
    """« Atelier d'été » devient `atelier_d_ete`. Le code ne change plus, même si le libellé change."""
    plain = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:40] or "type"
    code, number = base, 2
    while code in taken:
        code, number = f"{base}_{number}", number + 1
    return code


@dataclass(frozen=True)
class OptionList:
    """Liste modifiable de valeurs, chacune avec un code fixe, un libellé et un état. Sans code : une nouvelle."""

    max_items: int = 20
    max_length: int = 50
    type: str = field(default="list", init=False)

    def check(self, value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list) or not 1 <= len(value) <= self.max_items:
            raise InvalidValueError(f"une liste de 1 à {self.max_items} éléments est attendue.")
        if any(not isinstance(item, dict) or not isinstance(item.get("active"), bool) for item in value):
            raise InvalidValueError("chaque élément a un nom et un état.")
        labels = []
        for item in value:
            raw = item.get("label")
            labels.append(Text(self.max_length).check(" ".join(raw.split()) if isinstance(raw, str) else raw))
        if len({label.casefold() for label in labels}) < len(labels):
            raise InvalidValueError("deux éléments ont le même nom.")
        if not any(item["active"] for item in value):
            raise InvalidValueError("garde au moins un élément actif.")
        codes = [item["value"] for item in value if item.get("value") is not None]
        if any(not isinstance(code, str) or not re.fullmatch(r"[a-z0-9_]{1,50}", code) for code in codes):
            raise InvalidValueError("un code n'est pas valable.")
        taken = set(codes)
        if len(taken) < len(codes):
            raise InvalidValueError("deux éléments ont le même code.")
        cleaned = []
        for item, label in zip(value, labels, strict=True):
            code = item.get("value") or _new_code(label, taken)
            taken.add(code)
            cleaned.append({"value": code, "label": label, "active": item["active"]})
        return cleaned

    def show(self, value: Any) -> str:
        return ", ".join(item["label"] + ("" if item["active"] else " (désactivé)") for item in value)


def _plain(value: str) -> str:
    return unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().casefold()


@dataclass(frozen=True)
class Template(Text):
    """Texte d'un mail. Un champ mal écrit (« [Prenom] ») est corrigé, un champ inconnu est refusé."""

    one_line: bool = False

    def check(self, value: Any) -> str:
        cleaned = Text(self.max_length).check(value)
        if self.one_line:
            cleaned = " ".join(cleaned.split())
        known = {_plain(name): name for name in (FIRST_NAME, MEMBER_LINK)}

        def replace(match: re.Match[str]) -> str:
            name = known.get(_plain(match[0]))
            if name is None:
                raise InvalidValueError(f"champ inconnu : {match[0]}. Champs possibles : {', '.join(known.values())}.")
            return name

        return re.sub(r"\[[^\[\]\n]*\]", replace, cleaned)


@dataclass(frozen=True)
class Links:
    """Documents joints à un mail : un titre et un lien Google Drive. La liste peut être vide."""

    max_items: int = 10
    max_length: int = 100
    type: str = field(default="links", init=False)

    def check(self, value: Any) -> list[dict[str, str]]:
        if not isinstance(value, list) or len(value) > self.max_items:
            raise InvalidValueError(f"une liste de {self.max_items} documents au plus est attendue.")
        if any(not isinstance(item, dict) for item in value):
            raise InvalidValueError("chaque document a un titre et un lien.")
        cleaned = []
        for item in value:
            title, url = item.get("title"), item.get("url")
            title = Text(self.max_length).check(" ".join(title.split()) if isinstance(title, str) else title)
            url = Text(500).check(url)
            if not _is_drive_link(url):
                raise InvalidValueError(f"le lien de « {title} » doit être un lien Google Drive, en https://.")
            cleaned.append({"title": title, "url": url})
        return cleaned

    def show(self, value: Any) -> str:
        return ", ".join(f"{item['title']} ({item['url']})" for item in value) or "Aucun"


def _is_drive_link(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and parts.netloc in DRIVE_HOSTS and not re.search(r"\s", url)
    except ValueError:
        return False


Kind = Integer | Amount | Text | Flag | Choice | OptionList | Links
