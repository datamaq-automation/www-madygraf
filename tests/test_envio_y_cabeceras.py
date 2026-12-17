# SPDX-License-Identifier: AGPL-3.0-or-later
"""Envío de formularios: el SMTP corre fuera del event loop, el timeout se conserva y
no hay inyección de cabeceras por nombre, correo o asunto (\\r\\n)."""

import asyncio
import inspect
import re

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.adapters import correo_smtp
from src.adapters.correo_smtp import SmtpCorreo
from src.application.formularios import ServicioFormularios
from src.application.limite import LimitadorPorIP
from src.domain.formularios import DEFINICIONES, FormularioContacto
from src.infrastructure.fastapi.app import create_app
from tests.conftest import FIXTURES, CorreoFalso, settings_para

TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')
CONTACTO = next(d for d in DEFINICIONES if d.clave == "contacto")


class CorreoEnLoop(CorreoFalso):
    """Registra si el envío se ejecuta dentro del event loop (debería ser que no)."""

    def __init__(self) -> None:
        super().__init__()
        self.dentro_del_loop: bool | None = None

    def enviar(self, asunto: str, cuerpo: str, responder_a: str | None) -> None:
        try:
            asyncio.get_running_loop()
            self.dentro_del_loop = True
        except RuntimeError:
            self.dentro_del_loop = False
        super().enviar(asunto, cuerpo, responder_a)


def _cliente(correo) -> TestClient:
    settings = settings_para(
        FIXTURES / "contenido",
        FIXTURES / "redirecciones.yml",
        formularios_habilitados=True,
    )
    return TestClient(create_app(settings, correo=correo, limitador=LimitadorPorIP()))


def _post(cliente, **campos):
    encontrado = TOKEN.search(cliente.get("/contacto/").text)
    assert encontrado is not None, "el formulario no trae csrf_token"
    token = encontrado.group(1)
    datos = {
        "nombre": "Ana Pérez",
        "email": "ana@example.com",
        "mensaje": "Hola",
        "csrf_token": token,
    }
    datos.update(campos)
    return cliente.post("/contacto/", data=datos, follow_redirects=False)


# --- SMTP fuera del event loop ---------------------------------------------------------


def test_el_envio_corre_fuera_del_event_loop():
    correo = CorreoEnLoop()
    respuesta = _post(_cliente(correo))
    assert respuesta.status_code == 303
    assert correo.dentro_del_loop is False


def test_el_timeout_del_smtp_se_conserva():
    assert inspect.signature(SmtpCorreo.__init__).parameters["timeout"].default == 10.0


# --- regresión: inyección de cabeceras con \r\n ----------------------------------------

INYECCION = "Ana\r\nBcc: victima@example.com"


def test_nombre_con_crlf_no_se_acepta_en_el_modelo():
    with pytest.raises(ValidationError):
        FormularioContacto(nombre=INYECCION, email="ana@example.com", mensaje="Hola")


def test_correo_con_crlf_no_se_acepta_en_el_modelo():
    with pytest.raises(ValidationError):
        FormularioContacto(
            nombre="Ana",
            email="ana@example.com\r\nBcc: victima@example.com",
            mensaje="Hola",
        )


def test_post_con_crlf_en_el_nombre_responde_422_y_no_envia():
    correo = CorreoFalso()
    respuesta = _post(_cliente(correo), nombre=INYECCION)
    assert respuesta.status_code == 422
    assert correo.enviados == []


def test_post_con_crlf_en_el_correo_responde_422_y_no_envia():
    correo = CorreoFalso()
    respuesta = _post(
        _cliente(correo), email="ana@example.com\r\nBcc: victima@example.com"
    )
    assert respuesta.status_code == 422
    assert correo.enviados == []


def test_el_asunto_es_fijo_y_sin_saltos_de_linea():
    correo = CorreoFalso()
    servicio = ServicioFormularios(correo, LimitadorPorIP())
    datos = FormularioContacto(nombre="Ana", email="ana@example.com", mensaje="Hola")
    servicio.enviar(CONTACTO, datos, "203.0.113.1")
    asunto = correo.enviados[0]["asunto"]
    assert asunto == "[Web Madygraf] Contacto"
    assert "\r" not in asunto and "\n" not in asunto


class _SmtpFalso:
    """Reemplazo de smtplib.SMTP: guarda el mensaje que se enviaría."""

    enviados: list = []

    def __init__(self, *_args, **_kwargs) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        return None

    def starttls(self, **_kwargs) -> None:
        return None

    def send_message(self, mensaje) -> None:
        _SmtpFalso.enviados.append(mensaje)


def test_el_adaptador_smtp_no_deja_inyectar_cabeceras(monkeypatch):
    _SmtpFalso.enviados = []
    monkeypatch.setattr(correo_smtp.smtplib, "SMTP", _SmtpFalso)
    smtp = SmtpCorreo(
        "smtp.test", 587, None, None, "web@madygraf.test", "casilla@madygraf.test"
    )
    smtp.enviar("[Web Madygraf] Contacto", "Nombre: Ana", "ana@example.com")
    mensaje = _SmtpFalso.enviados[0]
    assert mensaje["Reply-To"] == "ana@example.com"
    assert "Bcc" not in mensaje
    assert "\r" not in mensaje["Subject"] and "\n" not in mensaje["Subject"]
