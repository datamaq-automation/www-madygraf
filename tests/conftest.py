# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fixtures comunes. Todo el contenido de tests es sintético (tests/fixtures/)."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.domain.formularios import ErrorEnvioCorreo
from src.infrastructure.config.settings import RAIZ, Settings
from src.infrastructure.fastapi.app import create_app

FIXTURES = Path(__file__).parent / "fixtures"

# SITE_BASE_URL es obligatoria en desde_entorno(); los tests usan un origen de prueba.
os.environ.setdefault("SITE_BASE_URL", "https://ejemplo.test")


def settings_para(
    directorio_contenido: Path,
    archivo_redirecciones: Path,
    formularios_habilitados: bool = True,
) -> Settings:
    return Settings(
        directorio_contenido=directorio_contenido,
        archivo_redirecciones=archivo_redirecciones,
        directorio_plantillas=RAIZ / "templates",
        directorio_estaticos=RAIZ / "static",
        base_url="https://ejemplo.test",
        formularios_habilitados=formularios_habilitados,
        # TestClient habla HTTP (http://testserver): sin esto el navegador de test no reenvía la cookie.
        cookie_secure=False,
    )


@pytest.fixture
def settings() -> Settings:
    return settings_para(FIXTURES / "contenido", FIXTURES / "redirecciones.yml")


@pytest.fixture
def cliente(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


class CorreoFalso:
    """Puerto de correo de test: guarda lo que se enviaría, sin SMTP."""

    def __init__(self, fallar: bool = False) -> None:
        self.fallar = fallar
        self.enviados: list[dict] = []

    def enviar(self, asunto: str, cuerpo: str, responder_a: str | None) -> None:
        if self.fallar:
            raise ErrorEnvioCorreo("simulado")
        self.enviados.append({"asunto": asunto, "cuerpo": cuerpo, "responder_a": responder_a})


@pytest.fixture
def correo() -> CorreoFalso:
    return CorreoFalso()


@pytest.fixture
def cliente_formularios(settings: Settings, correo: CorreoFalso) -> TestClient:
    return TestClient(create_app(settings, correo=correo, limitador=LimitadorPorIP()))
