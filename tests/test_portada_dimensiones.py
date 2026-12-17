# SPDX-License-Identifier: AGPL-3.0-or-later
"""Las imágenes de la portada (fondos y logos) declaran width/height: la página no salta al cargarlas (CLS)."""

import re

from fastapi.testclient import TestClient

from src.adapters.markdown import atributos_dimensiones
from src.application.limite import LimitadorPorIP
from src.infrastructure.fastapi.app import create_app
from tests.conftest import RAIZ, settings_para


def _portada() -> str:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(create_app(settings, limitador=LimitadorPorIP())).get("/").text


def test_todas_las_imagenes_de_la_portada_real_tienen_ancho_y_alto():
    imagenes = re.findall(r"<img\b[^>]*>", _portada())
    assert len(imagenes) >= 20
    sin_medidas = [i for i in imagenes if "width=" not in i or "height=" not in i]
    assert sin_medidas == []


def test_atributos_de_una_imagen_conocida_y_de_una_que_no_existe():
    assert re.fullmatch(r' width="\d+" height="\d+"', atributos_dimensiones("/static/uploads/2015/11/bg05-1030x580.jpg"))
    assert atributos_dimensiones("/static/uploads/no-existe.jpg") == ""


def test_rutas_fuera_de_static_no_se_miden():
    assert atributos_dimensiones("https://ejemplo.test/a.jpg") == ""
    assert atributos_dimensiones("/static/../src/domain/contenido.py") == ""
