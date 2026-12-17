# SPDX-License-Identifier: AGPL-3.0-or-later
"""Carga y validación del contenido YAML, sin HTTP."""

import shutil
from pathlib import Path

import pytest

from src.adapters.repositorio_yaml import cargar_contenido, cargar_redirecciones
from src.domain.contenido import ContenidoInvalido

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def copia(tmp_path):
    destino = tmp_path / "contenido"
    shutil.copytree(FIXTURES / "contenido", destino)
    return destino


def test_contenido_de_fixture_es_valido(copia):
    contenido = cargar_contenido(copia)
    assert {p.slug for p in contenido.paginas} == {"inicio", "servicios", "borrador"}
    assert {n.slug for n in contenido.notas} == {"nota-prueba", "nota-borrador"}


def test_redirecciones_de_fixture(tmp_path):
    datos = cargar_redirecciones(FIXTURES / "redirecciones.yml")
    assert [r.desde for r in datos.redirecciones] == ["/pagina-vieja-ejemplo/"]


def test_archivo_de_redirecciones_inexistente_es_vacio(tmp_path):
    assert cargar_redirecciones(tmp_path / "no-existe.yml").redirecciones == []


def test_yaml_malformado_es_contenido_invalido(copia):
    (copia / "paginas" / "servicios.yml").write_text("slug: [sin cerrar\n", encoding="utf-8")
    with pytest.raises(ContenidoInvalido, match="YAML malformado"):
        cargar_contenido(copia)


def test_sin_pagina_de_inicio_es_contenido_invalido(copia):
    (copia / "paginas" / "inicio.yml").unlink()
    with pytest.raises(ContenidoInvalido, match="inicio"):
        cargar_contenido(copia)


def test_slug_reservado_es_contenido_invalido(copia):
    (copia / "paginas" / "prize.yml").write_text("slug: prize\ntitulo: Trampa\n", encoding="utf-8")
    with pytest.raises(ContenidoInvalido, match="prize"):
        cargar_contenido(copia)


def test_campo_desconocido_no_repite_el_valor(copia):
    (copia / "paginas" / "servicios.yml").write_text(
        "slug: servicios\ntitulo: Servicios\nscript: SECRETO-123\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido) as error:
        cargar_contenido(copia)
    assert "script" in str(error.value)
    assert "SECRETO-123" not in str(error.value)


def test_slug_repetido_es_contenido_invalido(copia):
    (copia / "paginas" / "copia.yml").write_text("slug: servicios\ntitulo: Copia\n", encoding="utf-8")
    with pytest.raises(ContenidoInvalido, match="repetidos"):
        cargar_contenido(copia)


def test_redireccion_a_otro_host_es_invalida(tmp_path):
    archivo = tmp_path / "redirects.yml"
    archivo.write_text(
        "redirecciones:\n  - desde: /viejo/\n    hacia: //evil.test/\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido, match="hacia"):
        cargar_redirecciones(archivo)


def test_pagina_y_nota_con_mismo_slug_es_contenido_invalido(copia):
    (copia / "notas" / "servicios.yml").write_text(
        "slug: servicios\ntitulo: Nota\nfecha: 2026-01-01\n", encoding="utf-8"
    )
    with pytest.raises(ContenidoInvalido, match="coincide"):
        cargar_contenido(copia)
