# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sitemap generado solo desde contenido publicado."""


def test_sitemap_lista_solo_contenido_publicado(cliente):
    respuesta = cliente.get("/sitemap.xml")
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("application/xml")
    cuerpo = respuesta.text
    assert "<loc>https://ejemplo.test/</loc>" in cuerpo
    assert "<loc>https://ejemplo.test/servicios/</loc>" in cuerpo
    assert "<loc>https://ejemplo.test/nota-prueba/</loc>" in cuerpo
    assert "<lastmod>2026-02-01</lastmod>" in cuerpo
    assert "borrador" not in cuerpo
    assert "nota-borrador" not in cuerpo
    assert "/inicio/" not in cuerpo
