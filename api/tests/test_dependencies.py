"""Les dépendances de pyproject.toml (lues par Vercel) et des requirements (CI, local) sont les mêmes."""

import tomllib
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent


def read_requirements(name: str) -> set[str]:
    lines = (API_DIR / name).read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.strip().startswith(("#", "-r"))}


def read_pyproject() -> dict:
    return tomllib.loads((API_DIR / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def test_dependances_d_execution_identiques():
    assert set(read_pyproject()["dependencies"]) == read_requirements("requirements.txt")


def test_dependances_de_dev_identiques():
    assert set(read_pyproject()["optional-dependencies"]["dev"]) == read_requirements("requirements-dev.txt")


def test_requirements_dev_inclut_l_execution():
    lines = (API_DIR / "requirements-dev.txt").read_text(encoding="utf-8").splitlines()
    assert "-r requirements.txt" in lines


def test_fastapi_declare_pour_vercel():
    assert any(dep.startswith("fastapi==") for dep in read_pyproject()["dependencies"])
