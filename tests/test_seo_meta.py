# SPDX-License-Identifier: AGPL-3.0-or-later
"""Canonical y Open Graph de páginas y notas: URL absoluta con el origen público, y título propio por página."""

from src.adapters.repositorio_yaml import cargar_contenido
from src.infrastructure.config.settings import RAIZ


def test_portada_tiene_canonical_y_og_absolutos(cliente):
    cuerpo = cliente.get("/").text
    assert '<link rel="canonical" href="https://ejemplo.test/">' in cuerpo
    assert '<meta property="og:url" content="https://ejemplo.test/">' in cuerpo
    assert '<meta property="og:type" content="website">' in cuerpo


def test_pagina_usa_su_ruta_canonica_y_su_titulo(cliente):
    cuerpo = cliente.get("/servicios/").text
    assert '<link rel="canonical" href="https://ejemplo.test/servicios/">' in cuerpo
    assert '<meta property="og:url" content="https://ejemplo.test/servicios/">' in cuerpo
    assert '<meta property="og:title" content="Servicios de prueba · Madygraf">' in cuerpo


def test_nota_es_article_con_canonical(cliente):
    cuerpo = cliente.get("/nota-prueba/").text
    assert '<link rel="canonical" href="https://ejemplo.test/nota-prueba/">' in cuerpo
    assert '<meta property="og:type" content="article">' in cuerpo


def test_og_description_solo_si_la_pagina_la_tiene(cliente):
    # La portada de fixtures tiene descripción; servicios y la nota no.
    assert 'property="og:description" content="Descripción sintética."' in cliente.get("/").text
    assert 'property="og:description"' not in cliente.get("/servicios/").text
    assert 'property="og:description"' not in cliente.get("/nota-prueba/").text


def test_error_no_lleva_canonical(cliente):
    cuerpo = cliente.get("/no-existe-esta-pagina/").text
    assert "rel=\"canonical\"" not in cuerpo
    assert "og:url" not in cuerpo


def test_canonical_ignora_la_query(cliente):
    cuerpo = cliente.get("/servicios/?utm_source=x").text
    assert '<link rel="canonical" href="https://ejemplo.test/servicios/">' in cuerpo


def test_titulos_de_contenido_real_son_unicos():
    contenido = cargar_contenido(RAIZ / "data" / "content")
    titulos = [p.titulo for p in contenido.paginas if p.publicado]
    titulos += [n.titulo for n in contenido.notas if n.publicado]
    assert len(titulos) == len(set(titulos))
