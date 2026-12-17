# SPDX-License-Identifier: AGPL-3.0-or-later
"""Los logos de la portada se muestran todos (grilla que envuelve), sin una tira con scroll horizontal oculto."""

import re


def _regla(css: str, selector: str) -> str:
    return re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", css).group(1)


def test_logos_en_grilla_que_envuelve_y_sin_scroll_horizontal(cliente):
    css = cliente.get("/static/css/main.css").text
    regla = _regla(css, ".portada-socios")
    assert "flex-wrap: wrap" in regla
    assert "overflow-x" not in regla
    assert "scroll-snap" not in css
