"""Chargé avant tout test : les tests ne lisent jamais api/.env, ni la base de dev, ni une clé d'envoi."""

from app.core.config import Settings

Settings.model_config["env_file"] = None
