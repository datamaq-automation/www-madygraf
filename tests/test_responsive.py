# SPDX-License-Identifier: AGPL-3.0-or-later
"""Las imágenes del contenido no desbordan el ancho en móvil."""


def test_imagenes_del_contenido_se_ajustan_al_ancho(cliente):
    css = cliente.get("/static/css/main.css").text
    assert ".contenido img { max-width: 100%; height: auto; }" in css
