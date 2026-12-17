# SPDX-License-Identifier: AGPL-3.0-or-later
"""Redirecciones de slugs viejos (301) desde redirects.yml."""

from fastapi.testclient import TestClient

from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para


def test_slug_viejo_redirige_301_con_barra(cliente):
    respuesta = cliente.get("/pagina-vieja-ejemplo/", follow_redirects=False)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/servicios/"


def test_slug_viejo_sin_barra_redirige_301(cliente):
    respuesta = cliente.get("/pagina-vieja-ejemplo", follow_redirects=False)
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/servicios/"


def test_sin_redirecciones_el_slug_viejo_es_404(settings, tmp_path):
    vacio = tmp_path / "redirects.yml"
    vacio.write_text("redirecciones: []\n", encoding="utf-8")
    cliente = TestClient(create_app(settings_para(settings.directorio_contenido, vacio)))
    assert cliente.get("/pagina-vieja-ejemplo/", follow_redirects=False).status_code == 404
