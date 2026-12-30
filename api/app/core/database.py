"""Connexion à la base Supabase, avec le rôle eb_api (décision 0012).

En dev et en prod, DATABASE_URL vise le transaction pooler Supabase (port 6543) : chaque
fonction Vercel ouvre une connexion par requête et la rend aussitôt. D'où :
- pas de pool côté API (NullPool), le pooler Supabase s'en charge ;
- pas de requêtes préparées (prepare_threshold=None), incompatibles avec le mode transaction ;
- les réglages app.* sont posés avec set_config(..., true), donc valables pour la transaction.
"""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

APPLICATION_NAME = "espace-bureau-api"
CONNECT_TIMEOUT_SECONDS = 5


def sqlalchemy_url(database_url: str) -> str:
    """Supabase donne une URL postgresql:// ; SQLAlchemy doit utiliser le pilote psycopg 3."""
    for prefix in ("postgresql://", "postgres://"):
        if database_url.startswith(prefix):
            return "postgresql+psycopg://" + database_url[len(prefix) :]
    return database_url


def build_engine(database_url: str) -> Engine | None:
    if not database_url:
        return None
    return create_engine(
        sqlalchemy_url(database_url),
        poolclass=NullPool,
        # Une erreur SQL ne recopie jamais les valeurs (texte cherché, adresse) dans les journaux.
        hide_parameters=True,
        connect_args={
            "prepare_threshold": None,
            "connect_timeout": CONNECT_TIMEOUT_SECONDS,
            "application_name": APPLICATION_NAME,
        },
    )


engine = build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine) if engine else None


def get_db() -> Generator[Session, None, None]:
    """Dépendance FastAPI : une session par requête. À utiliser une fois les modules branchés."""
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL n'est pas configurée")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
