# SPDX-License-Identifier: AGPL-3.0-or-later
"""Accesibilidad básica: salto al contenido y foco visible."""


def test_enlace_saltar_apunta_al_main(cliente):
    html = cliente.get("/").text
    assert 'href="#contenido"' in html
    assert 'id="contenido"' in html


def test_css_define_foco_visible(cliente):
    css = cliente.get("/static/css/main.css").text
    assert "a:focus-visible" in css
