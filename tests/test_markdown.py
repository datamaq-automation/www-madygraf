# SPDX-License-Identifier: AGPL-3.0-or-later
"""El renderizador no deja pasar HTML crudo ni enlaces javascript:."""

from src.adapters.markdown import renderizar_markdown


def test_html_crudo_queda_escapado():
    salida = renderizar_markdown("<img src=x onerror=alert(1)>")
    assert "<img" not in salida
    assert "&lt;img" in salida


def test_enlace_javascript_no_se_renderiza_como_enlace():
    salida = renderizar_markdown("[x](javascript:alert(1))")
    assert "href" not in salida
