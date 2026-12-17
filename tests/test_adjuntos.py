# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adjuntos de WordPress servidos en su ruta original (/wp-content/uploads/...)."""
import dataclasses
import unicodedata
import urllib.parse

from fastapi.testclient import TestClient

from src.infrastructure.fastapi.app import create_app
from tests.conftest import FIXTURES, LimitadorPorIP, settings_para

CATALOGO = "/wp-content/uploads/2018/04/Catálogo-prueba.pdf"


def _cliente(tmp_path, redirecciones: str = "redirecciones: []\n") -> TestClient:
    (tmp_path / "redirecciones.yml").write_text(redirecciones, encoding="utf-8")
    (tmp_path / "static").mkdir(exist_ok=True)
    base = settings_para(FIXTURES / "contenido", tmp_path / "redirecciones.yml")
    settings = dataclasses.replace(base, directorio_estaticos=tmp_path / "static")
    return TestClient(create_app(settings, limitador=LimitadorPorIP()))


def test_adjunto_se_sirve_en_su_ruta_original(tmp_path):
    destino = tmp_path / "static" / "wp-content" / "uploads" / "2018" / "04"
    destino.mkdir(parents=True)
    (destino / "Catálogo-prueba.pdf").write_bytes(b"%PDF-1.4 prueba")
    respuesta = _cliente(tmp_path).get(urllib.parse.quote(CATALOGO))
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.content == b"%PDF-1.4 prueba"


def test_adjunto_inexistente_sigue_la_redireccion(tmp_path):
    redirecciones = (
        "redirecciones:\n"
        "- desde: /wp-content/uploads/2015/11/viejo.jpg\n"
        "  hacia: /static/uploads/2015/11/viejo.jpg\n"
    )
    respuesta = _cliente(tmp_path, redirecciones).get(
        "/wp-content/uploads/2015/11/viejo.jpg", follow_redirects=False
    )
    assert respuesta.status_code == 301
    assert respuesta.headers["location"] == "/static/uploads/2015/11/viejo.jpg"


def test_adjunto_inexistente_sin_redireccion_responde_404(tmp_path):
    # Años desde 2026 inexistentes son spam (410, ver test_spam_general.py); este caso usa un año del export viejo.
    assert _cliente(tmp_path).get("/wp-content/uploads/2019/01/nada.jpg").status_code == 404


def test_adjunto_no_sale_del_directorio(tmp_path):
    (tmp_path / "secreto.txt").write_text("no publicar", encoding="utf-8")
    respuesta = _cliente(tmp_path).get("/wp-content/uploads/%2e%2e/%2e%2e/secreto.txt")
    assert respuesta.status_code != 200
    assert "no publicar" not in respuesta.text


def test_adjunto_responde_igual_en_nfc_y_nfd(tmp_path):
    destino = tmp_path / "static" / "wp-content" / "uploads" / "2018" / "04"
    destino.mkdir(parents=True)
    (destino / "Catálogo-prueba.pdf").write_bytes(b"%PDF-1.4 prueba")
    nfd = unicodedata.normalize("NFD", CATALOGO)
    assert nfd != CATALOGO
    cliente = _cliente(tmp_path)
    for ruta in (CATALOGO, nfd):
        respuesta = cliente.get(urllib.parse.quote(ruta))
        assert respuesta.status_code == 200, ruta
        assert respuesta.content == b"%PDF-1.4 prueba"
