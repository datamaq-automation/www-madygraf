# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validación Pydantic de los formularios."""

import pytest
from pydantic import ValidationError

from src.domain.formularios import FormularioContacto, FormularioEmergencia

VALIDO = {"nombre": "  Ana Pérez  ", "email": "ana@example.com", "mensaje": "Hola"}


def test_recorta_espacios_y_acepta_datos_validos():
    datos = FormularioContacto.model_validate(VALIDO)
    assert datos.nombre == "Ana Pérez"
    assert datos.telefono == ""
    assert datos.url_sitio == ""


def test_rechaza_campos_desconocidos():
    with pytest.raises(ValidationError):
        FormularioContacto.model_validate({**VALIDO, "script": "x"})


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("email", "ana@@example"),
        ("email", "ana@example.com\nBcc: otro@example.com"),
        ("nombre", "Ana<br>"),
        ("nombre", "Ana\tPérez"),
        ("mensaje", "   "),
        ("telefono", "12"),
    ],
)
def test_rechaza_valores_fuera_de_regla(campo, valor):
    with pytest.raises(ValidationError):
        FormularioContacto.model_validate({**VALIDO, campo: valor})


def test_mensaje_admite_saltos_de_linea():
    datos = FormularioContacto.model_validate({**VALIDO, "mensaje": "línea 1\nlínea 2"})
    assert "\n" in datos.mensaje


def test_emergencia_exige_telefono_y_ubicacion():
    with pytest.raises(ValidationError):
        FormularioEmergencia.model_validate({"nombre": "Carla", "descripcion": "x", "ubicacion": "Ruta 9"})
