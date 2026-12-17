# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contenido inválido impide arrancar. Los errores no repiten el contenido."""

import shutil

import pytest

from src.adapters.repositorio_yaml import cargar_contenido, cargar_redirecciones
from src.domain.contenido import ContenidoInvalido
from src.infrastructure.fastapi.app import create_app
from tests.conftest import FIXTURES, settings_para


@pytest.fixture
def copia(tmp_path):
    destino = tmp_path / "contenido"
    shutil.copytree(FIXTURES / "contenido", destino)
    return destino


def _app_con(copia):
    return create_app(settings_para(copia, FIXTURES / "redirecciones.yml"))


def test_contenido_de_fixture_es_valido(copia):
    assert cargar_contenido(copia).paginas


def test_yaml_malformado_impide_arrancar(copia):
    (copia / "paginas" / "servicios.yml").write_text("slug: [sin cerrar\n", encoding="utf-8")
    with pytest.raises(ContenidoInvalido, match="YAML malformado"):
        _app_con(copia)


def test_sin_pagina_de_inicio_impide_arrancar(copia):
    (copia / "paginas" / "inicio.yml").unlink()
    with pytest.raises(ContenidoInvalido, match="inicio"):
        _app_con(copia)


def test_slug_reservado_impide_arrancar(copia):
    (copia / "paginas" / "prize.yml").write_text(
        "slug: prize\ntitulo: Trampa\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido, match="prize"):
        _app_con(copia)


def test_campo_desconocido_impide_arrancar_sin_repetir_el_valor(copia):
    (copia / "paginas" / "servicios.yml").write_text(
        "slug: servicios\ntitulo: Servicios\nscript: SECRETO-123\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido) as error:
        _app_con(copia)
    assert "script" in str(error.value)
    assert "SECRETO-123" not in str(error.value)


def test_slug_repetido_impide_arrancar(copia):
    (copia / "paginas" / "copia.yml").write_text(
        "slug: servicios\ntitulo: Copia\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido, match="repetidos"):
        _app_con(copia)


def test_redireccion_a_otro_host_impide_arrancar(tmp_path):
    archivo = tmp_path / "redirects.yml"
    archivo.write_text(
        "redirecciones:\n  - desde: /viejo/\n    hacia: //evil.test/\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido, match="hacia"):
        cargar_redirecciones(archivo)
