# SPDX-License-Identifier: AGPL-3.0-or-later
"""Allowlist de adjuntos: solo imágenes y pdf se sirven desde static/wp-content/uploads/, por ambas rutas."""
import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.fastapi.app import create_app
from src.infrastructure.fastapi.rutas import es_adjunto_permitido
from tests.conftest import FIXTURES, LimitadorPorIP, settings_para

NO_PERMITIDOS = [
    "evil.php",
    "evil.PHP",
    "evil.phtml",
    "evil.php5",
    "evil.html",
    "evil.htm",
    "evil.svg",
    "evil.js",
    "evil.xml",
    "evil.txt",
    "evil.php.jpg.exe",
    "sinextension",
]


def _cliente(tmp_path) -> TestClient:
    (tmp_path / "redirecciones.yml").write_text("redirecciones: []\n", encoding="utf-8")
    base = settings_para(FIXTURES / "contenido", tmp_path / "redirecciones.yml")
    settings = dataclasses.replace(base, directorio_estaticos=tmp_path / "static")
    return TestClient(create_app(settings, limitador=LimitadorPorIP()))


@pytest.fixture
def adjuntos(tmp_path):
    destino = tmp_path / "static" / "wp-content" / "uploads" / "2018" / "04"
    destino.mkdir(parents=True)
    for nombre in NO_PERMITIDOS:
        (destino / nombre).write_bytes(b"<?php echo 1; ?>")
    (destino / "foto.jpg").write_bytes(b"jpg")
    (destino / "foto.PNG").write_bytes(b"png")
    (destino / "catalogo.pdf").write_bytes(b"%PDF-1.4")
    (destino / "x.php.jpg").write_bytes(b"jpg")
    return tmp_path


@pytest.mark.parametrize("nombre", NO_PERMITIDOS)
@pytest.mark.parametrize("prefijo", ["/wp-content/uploads/", "/static/wp-content/uploads/"])
def test_extension_no_permitida_responde_404(adjuntos, prefijo, nombre):
    respuesta = _cliente(adjuntos).get(f"{prefijo}2018/04/{nombre}")
    assert respuesta.status_code == 404
    assert b"<?php" not in respuesta.content


@pytest.mark.parametrize("nombre", ["foto.jpg", "foto.PNG", "catalogo.pdf", "x.php.jpg"])
@pytest.mark.parametrize("prefijo", ["/wp-content/uploads/", "/static/wp-content/uploads/"])
def test_extension_permitida_se_sirve(adjuntos, prefijo, nombre):
    respuesta = _cliente(adjuntos).get(f"{prefijo}2018/04/{nombre}")
    assert respuesta.status_code == 200


@pytest.mark.parametrize(
    "nombre, esperado",
    [
        ("a.jpg", True),
        ("a.JPEG", True),
        ("a.webp", True),
        ("a.pdf", True),
        ("carpeta/a.png", True),
        ("a.php", False),
        ("a.svg", False),
        ("a.html", False),
        ("a", False),
    ],
)
def test_es_adjunto_permitido(nombre, esperado):
    assert es_adjunto_permitido(nombre) is esperado
