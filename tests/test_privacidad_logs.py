# SPDX-License-Identifier: AGPL-3.0-or-later
"""Privacidad: en ningún camino de los formularios un log contiene datos del visitante ni su IP.

Cubre contacto, cotización y emergencia en: envío correcto, fallo de correo, límite por IP, tope
global, tope por correo, campo trampa, validación fallida y CSRF inválido. Ver docs/PRIVACIDAD-TECNICA.md.
"""

import dataclasses
import logging

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.fastapi.app import create_app
from tests.conftest import CorreoFalso
from tests.test_formularios import FORMULARIOS, _post

IP_VISITANTE = "203.0.113.77"
# Marca que prueba que el camino se recorrió de verdad (si no, el test pasaría sin ejercitarlo).
MARCAS = {
    "enviado": "envio_correcto",
    "fallo": "envio_fallido",
    "limite": "limite_alcanzado",
    "tope_global": "tope_alcanzado formulario=%s motivo=global",
    "tope_correo": "tope_alcanzado formulario=%s motivo=correo",
}
CAMINOS = ["enviado", "fallo", "limite", "tope_global", "tope_correo", "trampa", "invalido", "csrf"]


def _datos_sensibles(datos: dict[str, str]) -> list[str]:
    return [valor for valor in datos.values() if valor] + [IP_VISITANTE]


def _cliente(settings, camino: str) -> TestClient:
    ajustes = {}
    limitador = LimitadorPorIP()
    if camino == "limite":
        limitador = LimitadorPorIP(maximo=1)
    if camino == "tope_global":
        ajustes["formularios_tope_diario"] = 1
    if camino == "tope_correo":
        ajustes["formularios_tope_por_correo"] = 1
    correo = CorreoFalso(fallar=camino == "fallo")
    app = create_app(dataclasses.replace(settings, **ajustes), correo=correo, limitador=limitador)
    return TestClient(app, client=(IP_VISITANTE, 50000))


@pytest.mark.parametrize("camino", CAMINOS)
@pytest.mark.parametrize("ruta,datos,clave", FORMULARIOS)
def test_ningun_log_contiene_datos_del_visitante_ni_ip(settings, caplog, camino, ruta, datos, clave):
    if camino == "tope_correo" and "email" not in datos:
        pytest.skip("emergencia no tiene correo: no cuenta para el tope por correo")
    caplog.set_level(logging.DEBUG)
    cliente = _cliente(settings, camino)
    envio = dict(datos)
    if camino == "trampa":
        envio["url_sitio"] = "https://spam.example"
    if camino == "invalido":
        envio.pop("nombre")
    if camino == "csrf":
        cliente.post(ruta, data=envio, follow_redirects=False)
    else:
        _post(cliente, ruta, data=envio, follow_redirects=False)
        if camino in ("limite", "tope_global", "tope_correo"):
            # El primer envío consume el cupo; el segundo es el que se bloquea.
            _post(cliente, ruta, data=envio, follow_redirects=False)

    if camino in MARCAS:
        assert MARCAS[camino].replace("%s", clave) in caplog.text
    for texto in _datos_sensibles(envio):
        assert texto not in caplog.text, f"{camino}/{clave}: el log contiene {texto!r}"
    assert "testclient" not in caplog.text
