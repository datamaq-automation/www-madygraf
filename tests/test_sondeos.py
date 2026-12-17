# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sondeos de bots: nunca 2xx, con cuerpo mínimo (sin plantilla) y con las cabeceras de seguridad."""

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.app import create_app

SONDEOS = [
    "/wp-admin",
    "/wp-admin/",
    "/wp-admin/install.php",
    "/wp-login.php",
    "/wp-login",
    "/wp-includes/js/jquery.js",
    "/wp-content/plugins/x/readme.txt",
    "/wp-content/themes/x/style.css",
    "/wp-json/wp/v2/users",
    "/xmlrpc.php",
    "/xmlrpc",
    "/.env",
    "/.env.local",
    "/.git",
    "/.git/",
    "/.git/config",
    "/.git/HEAD",
    "/.aws/credentials",
    "/.ssh/id_rsa",
    "/.DS_Store",
    "/phpmyadmin/",
    "/phpMyAdmin/index.php",
    "/cgi-bin/test.cgi",
    "/vendor/phpunit/phpunit/src/Util/PHP/eval-stdin.php",
    "/shell.php",
    "/a/b/c.php",
    "/c99.php.suspected",
    "/backup.sql",
    "/backup.zip",
    "/config.bak",
    "/admin.asp",
    "/index.jsp",
    "/prize",
    "/prize/x",
    "/administrator/",
    "/wp-config.php",
    "/wp-config.php.bak",
    "/etc/passwd",
    "/../../etc/passwd",
    "/%2e%2e/%2e%2e/etc/passwd",
    "/.env%00.jpg",
]
METODOS = ["get", "head", "post", "put", "delete", "options"]


@pytest.fixture(scope="module")
def cliente_real():
    return TestClient(create_app(Settings.desde_entorno()))


@pytest.mark.parametrize("ruta", SONDEOS)
@pytest.mark.parametrize("metodo", METODOS)
def test_sondeo_nunca_responde_2xx(cliente_real, ruta, metodo):
    respuesta = getattr(cliente_real, metodo)(ruta, follow_redirects=False)
    assert respuesta.status_code >= 400 or respuesta.status_code in (301, 308)
    assert not 200 <= respuesta.status_code < 300, f"{metodo.upper()} {ruta}"


@pytest.mark.parametrize(
    "ruta, codigo",
    [("/wp-login.php", 404), ("/.env", 404), ("/.git/config", 404), ("/xmlrpc.php", 404), ("/prize/x", 410)],
)
def test_sondeo_responde_cuerpo_minimo_sin_plantilla(cliente_real, ruta, codigo):
    respuesta = cliente_real.get(ruta, follow_redirects=False)
    assert respuesta.status_code == codigo
    assert respuesta.headers["content-type"].startswith("text/plain")
    assert len(respuesta.content) < 20
    assert "<" not in respuesta.text
    assert respuesta.headers["x-robots-tag"] == "noindex, nofollow"


def test_sondeo_conserva_las_cabeceras_de_seguridad(cliente_real):
    respuesta = cliente_real.get("/.env", follow_redirects=False)
    assert respuesta.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in respuesta.headers
    assert respuesta.headers["x-frame-options"] == "DENY"


def test_pagina_inexistente_normal_sigue_con_plantilla(cliente_real):
    respuesta = cliente_real.get("/esta-pagina-no-existe/", follow_redirects=False)
    assert respuesta.status_code == 404
    assert "text/html" in respuesta.headers["content-type"]


@pytest.mark.parametrize("ruta", ["/", "/.env", "/prize/x", "/esta-pagina-no-existe/", "/health"])
def test_cabeceras_de_aislamiento_en_toda_respuesta(cliente_real, ruta):
    respuesta = cliente_real.get(ruta, follow_redirects=False)
    assert respuesta.headers["cross-origin-opener-policy"] == "same-origin"
    assert respuesta.headers["x-permitted-cross-domain-policies"] == "none"
    assert respuesta.headers["cross-origin-resource-policy"] == "same-site"
