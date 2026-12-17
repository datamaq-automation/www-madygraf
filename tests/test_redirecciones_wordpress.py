# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rutas de WordPress: redirecciones 301 de lo migrado y 404 de lo que no se replica."""

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para


@pytest.fixture(scope="module")
def cliente_real() -> TestClient:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(
        create_app(settings, limitador=LimitadorPorIP()), follow_redirects=False
    )


@pytest.mark.parametrize(
    "ruta, destino",
    [
        ("/politica-privacidad/", "/politica-de-privacidad/"),
        ("/wp-sitemap.xml", "/sitemap.xml"),
        ("/servicios/almacenamiento-de-papel/", "/almacenamiento-de-papel/"),
        ("/?p=3", "/politica-de-privacidad/"),
        ("/?p=980", "/wendy-goldman-detras-de-cada-trabajador-hay-una-familia/"),
        ("/?p=1045", "/catalogo-20172018/"),
        ("/?p=607", "/servicios/"),
        ("/?p=560", "/"),
        ("/servicios/?p=607", "/servicios/"),
    ],
)
def test_redireccion_301_al_destino(cliente_real, ruta, destino):
    respuesta = cliente_real.get(ruta)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == destino


def test_id_no_migrado_responde_404_y_no_portada(cliente_real):
    assert cliente_real.get("/?p=999999").status_code == 404


@pytest.mark.parametrize("ruta", ["/feed/", "/tag/prensa/"])
def test_rutas_de_wordpress_que_no_se_replican_responden_404(cliente_real, ruta):
    # Etiquetas de spam (`/tag/…casino…`) responden 410: ver tests/test_spam_general.py.
    assert cliente_real.get(ruta).status_code == 404


@pytest.mark.parametrize("ruta", ["/category/noticias/", "/author/admin/"])
def test_categorias_y_autores_de_wordpress_responden_410(cliente_real, ruta):
    assert cliente_real.get(ruta).status_code == 410
