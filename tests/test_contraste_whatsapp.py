# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contraste WCAG 1.4.11 (3:1 para gráficos) del botón flotante de WhatsApp: ícono blanco sobre su fondo."""
import re


def _luminancia(hexa: str) -> float:
    r, g, b = (int(hexa[i : i + 2], 16) / 255 for i in (1, 3, 5))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contraste_con_blanco(hexa: str) -> float:
    return 1.05 / (_luminancia(hexa) + 0.05)


def _fondo(css: str, selector: str) -> str:
    regla = re.search(re.escape(selector) + r" \{([^}]*)\}", css).group(1)
    return re.search(r"background: (#[0-9a-f]{6})", regla).group(1)


def test_boton_whatsapp_tiene_contraste_suficiente_en_reposo_y_con_foco(cliente):
    css = cliente.get("/static/css/main.css").text
    reposo = _fondo(css, ".whatsapp-flotante")
    foco = _fondo(css, ".whatsapp-flotante:hover, .whatsapp-flotante:focus")
    assert _contraste_con_blanco(reposo) >= 3
    assert _contraste_con_blanco(foco) >= 3
