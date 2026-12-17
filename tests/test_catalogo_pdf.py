# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catálogo 2017/2018: el PDF sale en su ruta original y la nota enlaza a ella."""
import hashlib
import unicodedata
import urllib.parse
from pathlib import Path

from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para

SHA256_CATALOGO = "3015f9015dc7ad5c9891838373095d7cd4b97eeb13f2877ce947d788a2e8f5e9"
RUTA = "/wp-content/uploads/2018/04/Cat%C3%A1logoMadygraf-versi%C3%B3ncomprimida.pdf"


def _cliente_real() -> TestClient:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(create_app(settings, limitador=LimitadorPorIP()))


def test_catalogo_responde_200_como_pdf_con_el_hash_verificado():
    respuesta = _cliente_real().get(RUTA)
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert hashlib.sha256(respuesta.content).hexdigest() == SHA256_CATALOGO


def test_catalogo_responde_200_tambien_en_forma_nfd():
    ruta_nfd = unicodedata.normalize("NFD", "/wp-content/uploads/2018/04/Catálogo" + "Madygraf-versióncomprimida.pdf")
    assert ruta_nfd != "/wp-content/uploads/2018/04/Catálogo" + "Madygraf-versióncomprimida.pdf"
    respuesta = _cliente_real().get(urllib.parse.quote(ruta_nfd))
    assert respuesta.status_code == 200
    assert hashlib.sha256(respuesta.content).hexdigest() == SHA256_CATALOGO


def test_nota_del_catalogo_enlaza_al_pdf():
    html = _cliente_real().get("/catalogo-20172018/").text
    assert f'href="{RUTA}"' in html
    assert "VER CATALOGO" in html
