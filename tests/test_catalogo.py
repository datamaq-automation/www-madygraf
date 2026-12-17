# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reglas de ruteo del caso de uso Catalogo, sin HTTP."""

from pathlib import Path

import pytest

from src.adapters.repositorio_yaml import cargar_contenido, cargar_redirecciones
from src.application.catalogo import Catalogo, TipoResolucion

FIXTURES = Path(__file__).parent / "fixtures"
T = TipoResolucion


@pytest.fixture
def catalogo() -> Catalogo:
    contenido = cargar_contenido(FIXTURES / "contenido")
    redirecciones = cargar_redirecciones(FIXTURES / "redirecciones.yml")
    return Catalogo(contenido, redirecciones)


@pytest.mark.parametrize("ruta", ["/prize", "/prize/", "/prize/x", "/Prize/algo", "//prize/x"])  # ya decodificada por Starlette
def test_prize_es_gone(catalogo, ruta):
    assert catalogo.resolver(ruta).tipo is T.GONE


@pytest.mark.parametrize(
    "ruta",
    ["/wp-admin", "/wp-admin/admin-ajax.php", "/wp-login.php", "/xmlrpc.php", "/x/y.PHP", "/a.php/b"],
)
def test_wordpress_y_php_no_encontrados(catalogo, ruta):
    assert catalogo.resolver(ruta).tipo is T.NO_ENCONTRADA


@pytest.mark.parametrize("ruta", ["/servicios\\x/", "/servicios\\", "/x\ny/"])
def test_caracteres_prohibidos_no_encontrados(catalogo, ruta):
    assert catalogo.resolver(ruta).tipo is T.NO_ENCONTRADA


def test_raiz_es_pagina_de_inicio(catalogo):
    resolucion = catalogo.resolver("/")
    assert resolucion.tipo is T.PAGINA
    assert resolucion.pagina.slug == "inicio"


def test_pagina_sin_barra_pide_barra_final(catalogo):
    resolucion = catalogo.resolver("/servicios")
    assert resolucion.tipo is T.BARRA_FINAL
    assert resolucion.destino == "/servicios/"


def test_pagina_con_barra_es_pagina(catalogo):
    resolucion = catalogo.resolver("/servicios/")
    assert resolucion.tipo is T.PAGINA
    assert resolucion.pagina.slug == "servicios"


def test_slug_de_inicio_redirige_a_raiz(catalogo):
    resolucion = catalogo.resolver("/inicio/")
    assert resolucion.tipo is T.REDIRECCION
    assert resolucion.destino == "/"


def test_pagina_no_publicada_no_existe(catalogo):
    assert catalogo.resolver("/borrador/").tipo is T.NO_ENCONTRADA


def test_redireccion_con_y_sin_barra(catalogo):
    for ruta in ("/pagina-vieja-ejemplo/", "/pagina-vieja-ejemplo"):
        resolucion = catalogo.resolver(ruta)
        assert resolucion.tipo is T.REDIRECCION
        assert resolucion.destino == "/servicios/"


def test_nota_vive_en_la_raiz_como_el_sitio_viejo(catalogo):
    assert catalogo.resolver("/nota-prueba").tipo is T.BARRA_FINAL
    resolucion = catalogo.resolver("/nota-prueba/")
    assert resolucion.tipo is T.NOTA
    assert resolucion.nota.slug == "nota-prueba"


def test_notas_no_tienen_indice_propio(catalogo):
    assert catalogo.resolver("/notas/").tipo is T.NO_ENCONTRADA


def test_nota_no_publicada_no_existe(catalogo):
    assert catalogo.resolver("/nota-borrador/").tipo is T.NO_ENCONTRADA


def test_menu_y_sitemap_solo_con_contenido_publicado(catalogo):
    assert [p.slug for p in catalogo.paginas_en_menu()] == ["servicios"]
    rutas = [e.ruta for e in catalogo.entradas_sitemap()]
    assert "/borrador/" not in rutas
    assert "/nota-borrador/" not in rutas
    assert "/nota-prueba/" in rutas


def test_ruta_inexistente_sin_barra_da_404_directo(catalogo):
    assert catalogo.resolver("/nope-3539").tipo is T.NO_ENCONTRADA
    assert catalogo.resolver("/admin").tipo is T.NO_ENCONTRADA
    assert catalogo.resolver("/servicios").tipo is T.BARRA_FINAL
