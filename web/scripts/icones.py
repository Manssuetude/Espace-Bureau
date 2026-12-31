"""Icônes de l'app (EB-016) et logo des mails (EB-018), tous tirés de web/public/logo-M-1024.png, sans redessiner le « M ».

Depuis la racine du dépôt, avec Pillow : python3 web/scripts/icones.py
À relancer seulement si le logo change ; les images produites sont versionnées.
"""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
PUBLIC = ROOT / "web" / "public"
MAIL_LOGO = ROOT / "api" / "app" / "modules" / "socle" / "logo_mail.png"
WHITE = (255, 255, 255, 255)

# Nom, côté en pixels, part du côté occupée par le « M ». L'icône ronde d'Android peut couper tout
# ce qui dépasse d'un cercle de 80 % : le « M » y est plus petit.
ON_WHITE = (
    ("icon-192", 192, 0.76),
    ("icon-512", 512, 0.76),
    ("icon-maskable-512", 512, 0.54),
    ("apple-touch-icon", 180, 0.7),
    ("favicon-48", 48, 0.92),
)


def resized(mark: Image.Image, side: int, share: float) -> Image.Image:
    """Le « M » réduit et centré sur un carré transparent."""
    scale = side * share / max(mark.size)
    small = mark.resize((round(mark.width * scale), round(mark.height * scale)), Image.Resampling.LANCZOS)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(small, ((side - small.width) // 2, (side - small.height) // 2))
    return square


def main() -> None:
    logo = Image.open(PUBLIC / "logo-M-1024.png").convert("RGBA")
    mark = logo.crop(logo.getchannel("A").getbbox())
    print(f"« M » dans le logo : {mark.width} x {mark.height} px")
    for name, side, share in ON_WHITE:
        icon = Image.new("RGBA", (side, side), WHITE)
        icon.alpha_composite(resized(mark, side, share))
        icon.convert("RGB").save(PUBLIC / "icons" / f"{name}.png", optimize=True)
        print(f"{name} : agrandissement x{side * share / max(mark.size):.2f}")
    # Barre de notifications d'Android : seule la transparence compte, tout est peint en blanc.
    shape = resized(mark, 96, 0.92)
    badge = Image.new("RGBA", (96, 96), (255, 255, 255, 0))
    badge.putalpha(shape.getchannel("A"))
    badge.save(PUBLIC / "icons" / "badge-96.png", optimize=True)
    # Mails : le double de la taille affichée, pour rester net, sur fond transparent.
    logo.resize((144, 144), Image.Resampling.LANCZOS).save(MAIL_LOGO, optimize=True)


if __name__ == "__main__":
    main()
