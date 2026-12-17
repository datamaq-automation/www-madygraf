# SPDX-License-Identifier: AGPL-3.0-or-later
"""WCAG 1.3.5: los campos de datos personales declaran su propósito con autocomplete."""
import re


def test_contacto_declara_autocomplete_en_campos_personales(cliente_formularios):
    html = cliente_formularios.get("/contacto/").text
    for nombre, valor in [("nombre", "name"), ("email", "email"), ("telefono", "tel")]:
        patron = rf'<input id="{nombre}"[^>]*autocomplete="{valor}"'
        assert re.search(patron, html), nombre
