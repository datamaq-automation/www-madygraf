# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reglas fijas: 410 para /prize* y las páginas excluidas, 404 para WordPress y cualquier .php, /health."""

import pytest


@pytest.mark.parametrize(
    "ruta",
    ["/prize", "/prize/", "/prize/x", "/Prize/algo", "/%2Fprize/x", "/prize.php"],
)
def test_prize_responde_410(cliente, ruta):
    respuesta = cliente.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 410


@pytest.mark.parametrize("ruta", ["/index.php", "/index.php/", "/Index.PHP"])
def test_index_php_responde_410_sin_redirigir(cliente, ruta):
    # La portada de WordPress: 410 y noindex, nunca 301 a la portada.
    respuesta = cliente.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 410
    assert "location" not in respuesta.headers
    assert respuesta.headers["x-robots-tag"] == "noindex, nofollow"


@pytest.mark.parametrize(
    "ruta",
    [
        "/clientes",
        "/clientes/",
        "/hacete-socio/",
        "/talleres/",
        "/support-madygraf/",
        "/Support-Madygraf/",
    ],
)
def test_paginas_excluidas_responden_410_sin_redirigir(cliente, ruta):
    respuesta = cliente.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 410
    assert "location" not in respuesta.headers


@pytest.mark.parametrize(
    "ruta",
    [
        "/wp-admin",
        "/wp-admin/",
        "/wp-admin/admin-ajax.php",
        "/wp-login.php",
        "/xmlrpc.php",
        "/foo.php",
        "/index.php/extra",
        "/x/y.PHP",
        "/cualquiera.php/extra",
    ],
)
def test_wordpress_y_php_responden_404(cliente, ruta):
    respuesta = cliente.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 404


@pytest.mark.parametrize(
    "ruta",
    [
        "/index.php?prize/123",
        "/index.php?/prize/123",
        "/index.php?//prize/123",
        "/index.php?PRIZE/7",
        "/index.php?prize%2F123",
        "/?prize/1",
        "/?//prize/1",
        "/index.php?prize/1/",
        "/index.php?prize/1//",
        "/?prize/1/",
    ],
)
def test_prize_en_la_query_responde_410(cliente, ruta):
    respuesta = cliente.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 410


@pytest.mark.parametrize(
    "ruta",
    [
        "/?xxxxx/a123456.html",
        "/?Abc/Z9.html",
        "/?ABCDEF/b1.html",
        "/?abcde/f1234567.html",
        "/?abcde/f1234567.html/",
        "/?abcde/f1234567.html//",
        "/?abcde/1234567.html",
        "/?Abc/Z9.html/",
    ],
)
def test_firma_de_spam_en_la_portada_responde_410(cliente, ruta):
    respuesta = cliente.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 410


@pytest.mark.parametrize(
    "ruta",
    ["/?utm_source=x", "/?utm_source=x&utm_medium=y", "/?fbclid=abc", "/?gclid=abc"],
)
def test_portada_con_query_legitima_sigue_200(cliente, ruta):
    assert cliente.get(ruta, follow_redirects=False).status_code == 200


def test_portada_sin_query_sigue_200(cliente):
    assert cliente.get("/", follow_redirects=False).status_code == 200


def test_firma_de_portada_fuera_de_la_raiz_no_da_410(cliente):
    respuesta = cliente.get("/contacto/?xxxxx/a123456.html", follow_redirects=False)
    assert respuesta.status_code != 410


def test_wp_login_responde_404_aunque_sea_post(cliente):
    respuesta = cliente.post("/wp-login.php", follow_redirects=False)
    assert respuesta.status_code == 404


def test_health_sin_informacion_interna(cliente):
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}
