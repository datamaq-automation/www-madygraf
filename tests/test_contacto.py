# SPDX-License-Identifier: AGPL-3.0-or-later
"""Datos de contacto como en el sitio de WordPress: dos teléfonos y la dirección, en contacto y en el pie."""
import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para

DATOS = [
    "03327 334353",
    "03327 443312/13/53",
    "Ruta Panamericana km 36,7",
    "Garín, Buenos Aires, Argentina (B1619JWA)",
]


@pytest.fixture(scope="module")
def cliente_real() -> TestClient:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(create_app(settings, limitador=LimitadorPorIP()))


@pytest.mark.parametrize("dato", DATOS)
def test_contacto_muestra_los_datos(cliente_real, dato):
    assert dato in cliente_real.get("/contactenos/").text


@pytest.mark.parametrize("dato", DATOS)
def test_pie_muestra_los_datos_en_cualquier_pagina(cliente_real, dato):
    assert dato in cliente_real.get("/servicios/").text
