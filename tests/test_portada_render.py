# SPDX-License-Identifier: AGPL-3.0-or-later
"""Render de la portada: bloques en HTML, sin estilos en línea (CSP) y sin JS."""

import shutil

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.fastapi.app import create_app
from tests.conftest import FIXTURES, settings_para

PAGINA_CON_PORTADA = """\
slug: portada-prueba
titulo: Home Prueba
publicado: true
cuerpo: |
  ### [SERVICIOS](/servicios/)

  Texto del cuerpo.
portada:
  encabezado: COOPERATIVA DE PRUEBA
  frases: [UNO, DOS, TRES]
  fondo: /static/uploads/2015/11/bg05-1030x580.jpg
  servicios_titulo: CONOCÉ NUESTROS SERVICIOS
  servicios_texto: Clikeá en los botones para acceder
  servicios_fondo: /static/uploads/2015/02/photoMG-26.jpg
  botones:
    - {titulo: PREIMPRESIÓN, enlace: /preimpresion/}
    - {titulo: LOGÍSTICA, enlace: /logistica/}
  socios:
    - {imagen: /static/uploads/2015/11/partner-gente.jpg, alt: Gente}
"""


@pytest.fixture
def cliente(tmp_path):
    copia = tmp_path / "contenido"
    shutil.copytree(FIXTURES / "contenido", copia)
    (copia / "paginas" / "portada-prueba.yml").write_text(
        PAGINA_CON_PORTADA, encoding="utf-8"
    )
    settings = settings_para(copia, FIXTURES / "redirecciones.yml")
    return TestClient(create_app(settings))


def test_portada_muestra_encabezado_frases_botones_y_socios(cliente):
    html = cliente.get("/portada-prueba/").text
    assert '<h1 class="portada-encabezado">COOPERATIVA DE PRUEBA</h1>' in html
    assert html.count('class="portada-carrusel__item"') == 3
    assert 'href="/preimpresion/"' in html and 'href="/logistica/"' in html
    assert 'src="/static/uploads/2015/11/partner-gente.jpg" alt="Gente"' in html
    assert 'src="/static/uploads/2015/11/bg05-1030x580.jpg"' in html
    assert "CONOCÉ NUESTROS SERVICIOS" in html


def test_portada_conserva_el_cuerpo_markdown(cliente):
    assert 'href="/servicios/"' in cliente.get("/portada-prueba/").text


def test_portada_no_usa_estilos_en_linea_ni_scripts(cliente):
    html = cliente.get("/portada-prueba/").text
    assert "style=" not in html
    # Sin scripts en línea; el único permitido es el del aviso de reconstrucción, en la plantilla base.
    assert "<script" not in html.replace('<script src="/static/js/aviso.js" defer></script>', "")


def test_pagina_sin_portada_mantiene_su_titulo_visible(cliente):
    html = cliente.get("/servicios/").text
    assert 'class="portada-hero"' not in html
    assert "<h1>" in html
