# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aviso de reconstrucción: marcado accesible, texto editable y sin datos de contacto."""

import re

import pytest

from src.domain.aviso import AVISO_RECONSTRUCCION

INICIO_BLOQUE = '<div id="aviso-reconstruccion"'
FIN_BLOQUE = '<header class="cabecera">'


def _bloque(html: str) -> str:
    inicio = html.index(INICIO_BLOQUE)
    return html[inicio : html.index(FIN_BLOQUE, inicio)]


@pytest.mark.parametrize("ruta", ["/", "/servicios/", "/no-existe/"])
def test_aviso_en_todas_las_paginas(cliente, ruta):
    assert INICIO_BLOQUE in cliente.get(ruta).text


def test_aviso_arranca_oculto_y_antes_de_la_cabecera(cliente):
    html = cliente.get("/").text
    bloque = _bloque(html)
    assert " hidden>" in bloque.splitlines()[0]
    assert html.index(INICIO_BLOQUE) < html.index('<header class="cabecera">')


def test_aviso_es_una_banda_no_modal_etiquetada(cliente):
    bloque = _bloque(cliente.get("/").text)
    primera_linea = bloque.splitlines()[0]
    assert 'role="region"' in primera_linea
    assert 'aria-label="Aviso del sitio"' in primera_linea
    # No es un diálogo: no es modal ni se anuncia como tal.
    for prohibido in ('role="dialog"', "aria-modal", "inert", "tabindex"):
        assert prohibido not in bloque
    assert 'id="aviso-reconstruccion-texto"' in bloque


def test_css_de_la_banda_no_tapa_ni_oscura_la_pagina(cliente):
    css = cliente.get("/static/css/main.css").text
    regla = re.search(r"(?m)^\.aviso-reconstruccion \{([^}]*)\}", css).group(1)
    for prohibido in ("position: fixed", "position: absolute", "z-index", "rgba(0, 0, 0"):
        assert prohibido not in regla
    assert "aviso-abierto" not in css


def test_boton_entendido_es_de_tipo_button(cliente):
    bloque = _bloque(cliente.get("/").text)
    assert (
        '<button type="button" class="aviso-reconstruccion__boton" data-aviso-aceptar>Entendido</button>'
        in bloque
    )


def test_texto_del_aviso_sale_de_la_constante(cliente):
    html = cliente.get("/").text
    assert AVISO_RECONSTRUCCION.texto in html
    assert AVISO_RECONSTRUCCION.titulo in html
    assert "Sitio en reconstrucción" in html
    assert AVISO_RECONSTRUCCION.boton == "Entendido"


def test_texto_inicial_del_dueno():
    assert AVISO_RECONSTRUCCION.texto == (
        "Estamos reconstruyendo el sitio de Madygraf. Algunas secciones están en revisión "
        "y pueden verse incompletas. Gracias por tu paciencia."
    )


def test_aviso_sin_datos_de_contacto_ni_enlaces(cliente):
    bloque = _bloque(cliente.get("/").text)
    assert "<a " not in bloque
    assert "wa.me" not in bloque
    assert "03327" not in bloque
    assert not re.search(
        r"\d{2,}", re.sub(r"<[^>]+>", "", bloque).replace("Entendido", "")
    )
    texto_visible = re.sub(r"<[^>]+>", " ", bloque).lower()
    for prohibido in (
        "garín",
        "panamericana",
        "whatsapp",
        "@",
        "privacidad",
        "teléfono",
    ):
        assert prohibido not in texto_visible


def test_aviso_no_usa_codigo_en_linea(cliente):
    # La política de seguridad (script-src y style-src 'self') prohíbe scripts y estilos en línea.
    bloque = _bloque(cliente.get("/").text)
    assert "style=" not in bloque
    assert "<script" not in bloque


def test_css_oculta_el_aviso_con_hidden(cliente):
    css = cliente.get("/static/css/main.css").text
    assert ".aviso-reconstruccion[hidden] { display: none; }" in css


def test_script_del_aviso_se_carga_diferido_desde_el_origen(cliente):
    html = cliente.get("/").text
    assert '<script src="/static/js/aviso.js" defer></script>' in html


def test_js_del_aviso_se_sirve_como_javascript(cliente):
    respuesta = cliente.get("/static/js/aviso.js")
    assert respuesta.status_code == 200
    assert "javascript" in respuesta.headers["content-type"]
