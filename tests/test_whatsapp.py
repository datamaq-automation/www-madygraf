# SPDX-License-Identifier: AGPL-3.0-or-later
"""Botón flotante de WhatsApp (replica el del tema hijo de WordPress): en todas las páginas, sin estilos en línea."""
import pytest

ENLACE = 'href="https://wa.me/5491160003723"'


@pytest.mark.parametrize("ruta", ["/", "/servicios/", "/no-existe/"])
def test_boton_de_whatsapp_en_todas_las_paginas(cliente, ruta):
    html = cliente.get(ruta).text
    assert ENLACE in html
    assert 'target="_blank" rel="noopener noreferrer"' in html
    assert 'aria-label="Contactar por WhatsApp"' in html


def test_boton_de_whatsapp_va_al_final_del_cuerpo(cliente):
    html = cliente.get("/servicios/").text
    assert html.index(ENLACE) > html.index('<footer class="pie">')
    assert html.index(ENLACE) < html.index("</body>")


def test_boton_de_whatsapp_no_usa_estilos_en_linea(cliente):
    html = cliente.get("/servicios/").text
    assert "style=" not in html
