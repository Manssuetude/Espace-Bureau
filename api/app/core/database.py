"""Connexion à la base Supabase (projet manssuetude-dev en local). Non câblée pour l'instant."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url) if settings.database_url else None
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
