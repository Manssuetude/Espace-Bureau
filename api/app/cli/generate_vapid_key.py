"""Clé des notifications (EB-016) : python -m app.cli.generate_vapid_key

Affiche une nouvelle paire de clés VAPID dans le terminal. N'écrit aucun fichier, ne lit ni réglage
ni base. La clé privée va dans Bitwarden et dans Vercel (VAPID_PRIVATE_KEY, Sensitive) ; la
publique n'est à saisir nulle part, l'API la calcule.
"""

import base64

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def generate() -> tuple[str, str]:
    """(clé privée, clé publique), en base64url sans « = »."""
    key = ec.generate_private_key(ec.SECP256R1())
    private = key.private_numbers().private_value.to_bytes(32, "big")
    public = key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return encode(private), encode(public)


def main() -> None:
    private, public = generate()
    print(f"Clé publique (pour contrôle, rien à saisir) : {public}")
    print(f"VAPID_PRIVATE_KEY (SECRET, Bitwarden et Vercel) : {private}")


if __name__ == "__main__":
    main()
