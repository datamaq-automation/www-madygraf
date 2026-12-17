# SPDX-License-Identifier: AGPL-3.0-or-later
"""Favicon vacío en la plantilla base: el navegador deja de pedir /favicon.ico."""

from fastapi.testclient import TestClient


def test_base_declara_favicon_vacio(cliente: TestClient):
    html = cliente.get("/servicios/").text
    assert '<link rel="icon" href="data:,">' in html
