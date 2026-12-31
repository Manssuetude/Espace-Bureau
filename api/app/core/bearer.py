"""Secret partagé entre deux serveurs, dans l'en-tête `Authorization: Bearer <secret>`."""

import hmac


def bearer_matches(authorization: str | None, secret: str) -> bool:
    """Comparé à temps constant. Sans secret configuré, toujours faux : la route est fermée, même en local."""
    if not secret or not authorization:
        return False
    return hmac.compare_digest(authorization.encode(), f"Bearer {secret}".encode())
