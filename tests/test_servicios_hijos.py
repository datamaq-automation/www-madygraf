# SPDX-License-Identifier: AGPL-3.0-or-later
"""La página de Servicios enlaza a sus seis páginas hijas (como el submenú de WordPress)."""
import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para

HIJAS = [
    "/preimpresion/",
    "/impresion/",
    "/encuadernacion/",
    "/logistica/",
    "/almacenamiento-de-papel/",
    "/control-de-calidad/",
]


@pytest.fixture(scope="module")
def cliente_real() -> TestClient:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(create_app(settings, limitador=LimitadorPorIP()))


@pytest.mark.parametrize("ruta", HIJAS)
def test_servicios_enlaza_a_la_hija(cliente_real, ruta):
    assert f'href="{ruta}"' in cliente_real.get("/servicios/").text


@pytest.mark.parametrize("ruta", HIJAS)
def test_cada_hija_responde_200(cliente_real, ruta):
    assert cliente_real.get(ruta).status_code == 200
