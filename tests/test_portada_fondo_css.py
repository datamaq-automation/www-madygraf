# SPDX-License-Identifier: AGPL-3.0-or-later
"""El fondo de la portada llena su bloque: `.contenido img { height: auto }` no puede pisarlo.

La portada se renderiza dentro de <main class="contenido">. Con la regla `.portada-fondo` sola
(especificidad menor que `.contenido img`), a 390 px la foto medía su alto natural y dejaba una
franja plana bajo el texto del hero.
"""

import re


def _regla(css: str, selector: str) -> str:
    return re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", css).group(1)


def test_fondo_de_portada_gana_a_la_regla_de_imagenes_del_contenido(cliente):
    css = cliente.get("/static/css/main.css").text
    # El selector tiene que ser al menos tan específico como `.contenido img` (una clase y un elemento).
    regla = _regla(css, ".contenido .portada-fondo")
    assert "height: 100%" in regla
    assert "object-fit: cover" in regla
    assert "position: absolute" in regla
    assert not re.search(r"(?m)^\.portada-fondo \{", css), "queda una regla .portada-fondo menos específica"
