# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contraste WCAG AA del color de error en modo oscuro."""



def test_error_de_formulario_usa_variable_con_contraste_en_modo_oscuro(cliente):
    css = cliente.get("/static/css/main.css").text
    assert ".formulario .error { color: var(--error);" in css
    assert css.count("--error: #ff8f8f") == 2


# --- subtítulo del hero (texto grande: WCAG AA pide 3:1) ---------------------------------------

import re


def _canal(c: float) -> float:
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminancia(rgb: tuple[float, float, float]) -> float:
    r, g, b = (_canal(v / 255) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _rgb(hexa: str) -> tuple[int, int, int]:
    return tuple(int(hexa[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _regla(css: str, selector: str) -> str:
    return re.search(re.escape(selector) + r" \{([^}]*)\}", css).group(1)


def test_subtitulo_del_hero_tiene_contraste_aa_sobre_el_peor_fondo_posible(cliente):
    """El texto va sobre una foto con un velo (#082a57 al 50%). Peor caso: foto blanca bajo el velo."""
    css = cliente.get("/static/css/main.css").text
    texto = re.search(r"color: (#[0-9a-f]{6})", _regla(css, ".portada-carrusel")).group(1)
    velo = re.search(r"background: (#[0-9a-f]{6}); opacity: 0\.5", css).group(1)
    peor_fondo = tuple((v + 255) / 2 for v in _rgb(velo))
    claro, oscuro = sorted((_luminancia(_rgb(texto)), _luminancia(peor_fondo)), reverse=True)
    assert (claro + 0.05) / (oscuro + 0.05) >= 3


def test_banda_de_aviso_tiene_contraste_aa_en_modo_claro_y_oscuro(cliente):
    """La banda usa texto --fondo sobre fondo --acento. Texto normal: 4,5:1."""
    css = cliente.get("/static/css/main.css").text
    claro = re.search(r":root \{([^}]*)\}", css).group(1)
    oscuro = re.search(r':root\[data-theme="dark"\] \{([^}]*)\}', css).group(1)
    for tokens in (claro, oscuro):
        fondo = re.search(r"--fondo: (#[0-9a-f]{6})", tokens).group(1)
        acento = re.search(r"--acento: (#[0-9a-f]{6})", tokens).group(1)
        a, b = sorted((_luminancia(_rgb(fondo)), _luminancia(_rgb(acento))), reverse=True)
        assert (a + 0.05) / (b + 0.05) >= 4.5, (fondo, acento)
