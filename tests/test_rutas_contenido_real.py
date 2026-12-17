# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bordes de las rutas del contenido real: cada página y nota publicada responde, /prize* siempre 410."""

import pytest
from fastapi.testclient import TestClient

from src.adapters.repositorio_yaml import cargar_contenido
from src.infrastructure.config.settings import RAIZ, Settings
from src.infrastructure.fastapi.app import create_app


@pytest.fixture(scope="module")
def cliente_real():
    return TestClient(create_app(Settings.desde_entorno()))


@pytest.fixture(scope="module")
def contenido_real():
    return cargar_contenido(RAIZ / "data" / "content")


def test_hay_las_paginas_y_notas_esperadas(contenido_real):
    assert len(contenido_real.paginas) + 4 == 18  # 4 excluidas con 410 más las publicadas
    assert len(contenido_real.notas) == 4


def test_cada_pagina_publicada_responde_200_con_barra_final(cliente_real, contenido_real):
    for pagina in contenido_real.paginas:
        if pagina.inicio:
            continue
        ruta = f"/{pagina.slug}"
        redireccion = cliente_real.get(ruta, follow_redirects=False)
        assert redireccion.status_code == 301, ruta
        assert redireccion.headers["location"] == f"{ruta}/", ruta
        assert cliente_real.get(f"{ruta}/", follow_redirects=False).status_code == 200, ruta


def test_cada_nota_publicada_responde_200_con_barra_final(cliente_real, contenido_real):
    for nota in contenido_real.notas:
        ruta = f"/{nota.slug}"
        assert cliente_real.get(ruta, follow_redirects=False).status_code == 301, ruta
        assert cliente_real.get(f"{ruta}/", follow_redirects=False).status_code == 200, ruta


def test_slug_en_mayusculas_no_duplica_la_pagina(cliente_real, contenido_real):
    pagina = next(p for p in contenido_real.paginas if not p.inicio)
    assert cliente_real.get(f"/{pagina.slug.upper()}/", follow_redirects=False).status_code == 404


@pytest.mark.parametrize("metodo", ["get", "head", "post", "put", "delete", "options"])
def test_prize_responde_410_con_cualquier_metodo(cliente_real, metodo):
    assert getattr(cliente_real, metodo)("/prize/x", follow_redirects=False).status_code == 410


@pytest.mark.parametrize(
    "ruta",
    ["/prize?x=1", "/prize/a/b/c", "/PRIZE/", "/prizes", "/prize-winner", "/prize%2Fx", "/prize/%00"],
)
def test_prize_variantes_responden_410(cliente_real, ruta):
    assert cliente_real.get(ruta, follow_redirects=False).status_code == 410


def test_prize_con_query_de_wordpress_responde_410(cliente_real):
    assert cliente_real.get("/prize/?s=x", follow_redirects=False).status_code == 410
