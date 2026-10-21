"""Fixtures comunes. Todo el contenido de tests es sintético (tests/fixtures/)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.config.settings import RAIZ, Settings
from src.infrastructure.fastapi.app import create_app

FIXTURES = Path(__file__).parent / "fixtures"


def settings_para(directorio_contenido: Path, archivo_redirecciones: Path) -> Settings:
    return Settings(
        directorio_contenido=directorio_contenido,
        archivo_redirecciones=archivo_redirecciones,
        directorio_plantillas=RAIZ / "templates",
        directorio_estaticos=RAIZ / "static",
        base_url="https://ejemplo.test",
    )


@pytest.fixture
def settings() -> Settings:
    return settings_para(FIXTURES / "contenido", FIXTURES / "redirecciones.yml")


@pytest.fixture
def cliente(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))
