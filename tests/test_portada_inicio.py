# SPDX-License-Identifier: AGPL-3.0-or-later
"""La portada de inicio restaurada desde la revisión 1126 del sitio viejo (datos reales)."""

import re

import pytest
from fastapi.testclient import TestClient

from src.adapters.repositorio_yaml import cargar_contenido
from src.infrastructure.config.settings import RAIZ, Settings
from src.infrastructure.fastapi.app import create_app

PAGINAS_EXCLUIDAS = {
    "politica-privacidad",
    "clientes",
    "hacete-socio",
    "talleres",
    "support-madygraf",
}


@pytest.fixture(scope="module")
def contenido_real():
    return cargar_contenido(RAIZ / "data" / "content")


@pytest.fixture(scope="module")
def inicio(contenido_real):
    return next(p for p in contenido_real.paginas if p.inicio)


@pytest.fixture(scope="module")
def cliente_real():
    return TestClient(create_app(Settings.desde_entorno()))


def test_inicio_tiene_el_titulo_original(inicio):
    assert inicio.titulo == "Home Madygraf"


def test_encabezado_rotativo_tiene_tres_frases(inicio):
    assert inicio.portada is not None
    assert len(inicio.portada.frases) == 3


def test_botones_de_servicio_apuntan_a_paginas_publicadas(inicio, contenido_real):
    publicadas = {p.slug for p in contenido_real.paginas if p.publicado}
    botones = inicio.portada.botones
    assert [b.titulo for b in botones] == [
        "PREIMPRESIÓN",
        "IMPRESIÓN",
        "ENCUADERNACIÓN",
        "LOGÍSTICA",
        "ALMACENAMIENTO",
    ]
    for boton in botones:
        assert boton.enlace.strip("/") in publicadas, boton.enlace
        assert boton.enlace.strip("/") not in PAGINAS_EXCLUIDAS


def test_carrusel_de_socios_tiene_los_veinte_logos_de_la_revision(inicio):
    socios = inicio.portada.socios
    assert len(socios) == 20
    assert len({s.imagen for s in socios}) == 20


def test_unico_enlace_externo_es_el_video_del_negocio(inicio):
    texto = repr(inicio.portada.model_dump())
    externos = re.findall(r"https?://[^'\"\s]+", texto)
    assert externos == ["https://vimeo.com/145256972"]


def test_cuerpo_de_inicio_conserva_los_tres_bloques_de_servicio(inicio):
    enlaces = re.findall(r"^### \[[^\]]+\]\((/[^)]*)\)", inicio.cuerpo, re.MULTILINE)
    assert enlaces == ["/trayectoria/", "/preimpresion/", "/tecnologia/"]


def test_inicio_renderiza_portada_completa(cliente_real):
    html = cliente_real.get("/").text
    assert '<h1 class="portada-encabezado">COOPERATIVA MADYGRAF</h1>' in html
    assert html.count('class="portada-carrusel__item"') == 3
    assert html.count('class="portada-boton"') == 5
    assert html.count('class="portada-socios"') == 1
    assert html.count('<li><img src="/static/uploads/') == 20
    assert "style=" not in html


def test_video_se_muestra_como_enlace_de_texto_sin_embed(cliente_real):
    html = cliente_real.get("/").text
    assert '<a href="https://vimeo.com/145256972" rel="noopener noreferrer">Ver video</a>' in html
    assert "<iframe" not in html
    # Sin scripts en línea; el único permitido es el del aviso de reconstrucción, en la plantilla base.
    assert "<script" not in html.replace('<script src="/static/js/aviso.js" defer></script>', "")
