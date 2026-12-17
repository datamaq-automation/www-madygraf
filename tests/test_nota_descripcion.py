# SPDX-License-Identifier: AGPL-3.0-or-later
"""Campo `descripcion` opcional en Nota: default vacío, límite de largo y uso en meta y og:description."""

import shutil
from datetime import date

import pytest
from pydantic import ValidationError

from src.domain.contenido import Nota
from src.infrastructure.fastapi.app import create_app
from tests.conftest import FIXTURES, settings_para
from fastapi.testclient import TestClient


def test_descripcion_es_opcional_y_vacia_por_defecto():
    nota = Nota(slug="nota-x", titulo="Nota", fecha=date(2026, 1, 1))
    assert nota.descripcion == ""


def test_descripcion_tiene_limite_de_largo():
    with pytest.raises(ValidationError):
        Nota(slug="nota-x", titulo="Nota", fecha=date(2026, 1, 1), descripcion="x" * 301)


def test_nota_con_descripcion_la_emite_en_meta_y_og(tmp_path):
    contenido = tmp_path / "contenido"
    shutil.copytree(FIXTURES / "contenido", contenido)
    archivo = contenido / "notas" / "nota-prueba.yml"
    archivo.write_text(
        archivo.read_text(encoding="utf-8").replace(
            "resumen: Resumen sintético.",
            "resumen: Resumen sintético.\ndescripcion: Descripción de prueba.",
        ),
        encoding="utf-8",
    )
    settings = settings_para(contenido, FIXTURES / "redirecciones.yml")
    cliente = TestClient(create_app(settings))
    cuerpo = cliente.get("/nota-prueba/").text
    assert '<meta name="description" content="Descripción de prueba.">' in cuerpo
    assert '<meta property="og:description" content="Descripción de prueba.">' in cuerpo


def test_nota_sin_descripcion_no_emite_meta_description(cliente):
    cuerpo = cliente.get("/nota-prueba/").text
    assert 'name="description"' not in cuerpo
    assert 'property="og:description"' not in cuerpo
