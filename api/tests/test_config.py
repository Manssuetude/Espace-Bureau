"""Réglages (app/core/config.py) : variables vides et isolement des tests. Voir aussi test_config_guard.py."""

from pathlib import Path

import pytest

from app.core.config import Settings, get_settings

EXAMPLE = Path(__file__).resolve().parent.parent / ".env.example"


def test_le_modele_vide_garde_les_valeurs_par_defaut(monkeypatch: pytest.MonkeyPatch):
    names = [line.removesuffix("=") for line in EXAMPLE.read_text(encoding="utf-8").splitlines() if line[:1].isupper()]
    assert "GOOGLE_ALLOWED_DOMAIN" in names and all(name.replace("_", "").isalnum() for name in names)
    for name in names:
        monkeypatch.setenv(name, "")
    settings = Settings()
    assert settings.google_allowed_domain == "manssuetude.com"
    assert (settings.timezone, settings.session_cookie_secure) == ("Europe/Paris", True)
    assert (settings.database_url, settings.auth_secret) == ("", "")


def test_les_tests_ne_lisent_pas_le_fichier_env():
    assert Settings.model_config["env_file"] is None
    assert get_settings().resend_api_key == ""
