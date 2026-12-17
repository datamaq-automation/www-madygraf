# SPDX-License-Identifier: AGPL-3.0-or-later
"""CSRF en los formularios: token en el GET, rechazo sin token o con token ajeno, aceptación válida."""

import re

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.fastapi.app import create_app
from tests.conftest import CorreoFalso

CONTACTO = {
    "nombre": "Ana Pérez",
    "email": "ana@example.com",
    "telefono": "+54 11 5555-1234",
    "mensaje": "Hola, quisiera información.",
}
TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')
RUTAS = ["/contacto/", "/cotizacion/", "/emergencia/"]


def _token(html: str) -> str:
    encontrado = TOKEN.search(html)
    assert encontrado is not None, "el formulario no trae csrf_token"
    return encontrado.group(1)


def _nuevo_cliente(settings, correo):
    return TestClient(create_app(settings, correo=correo, limitador=LimitadorPorIP()))


@pytest.mark.parametrize("ruta", RUTAS)
def test_get_entrega_token_y_cookie_de_semilla(cliente_formularios, ruta):
    respuesta = cliente_formularios.get(ruta)
    assert respuesta.status_code == 200
    assert TOKEN.search(respuesta.text) is not None
    cookie = respuesta.headers.get("set-cookie", "")
    assert "madygraf_csrf=" in cookie
    assert "HttpOnly" in cookie
    assert "samesite=strict" in cookie.lower()


def test_get_con_cookie_existente_no_reemite_la_semilla(cliente_formularios):
    cliente_formularios.get("/contacto/")
    segunda = cliente_formularios.get("/contacto/")
    assert "madygraf_csrf=" not in segunda.headers.get("set-cookie", "")


def test_post_sin_token_responde_403_y_no_envia(settings, correo: CorreoFalso):
    cliente = _nuevo_cliente(settings, correo)
    cliente.get("/contacto/")  # tiene cookie, pero el formulario no manda token
    respuesta = cliente.post("/contacto/", data=CONTACTO, follow_redirects=False)
    assert respuesta.status_code == 403
    assert correo.enviados == []


def test_post_con_token_invalido_responde_403(cliente_formularios, correo: CorreoFalso):
    cliente_formularios.get("/contacto/")
    datos = {**CONTACTO, "csrf_token": "0" * 64}
    respuesta = cliente_formularios.post(
        "/contacto/", data=datos, follow_redirects=False
    )
    assert respuesta.status_code == 403
    assert correo.enviados == []


def test_post_sin_cookie_responde_403_aunque_el_token_sea_del_mismo_formulario(
    settings, correo: CorreoFalso
):
    cliente = _nuevo_cliente(settings, correo)
    token = _token(cliente.get("/contacto/").text)
    cliente.cookies.clear()
    datos = {**CONTACTO, "csrf_token": token}
    assert (
        cliente.post("/contacto/", data=datos, follow_redirects=False).status_code
        == 403
    )
    assert correo.enviados == []


def test_token_de_otra_sesion_se_rechaza(settings, correo: CorreoFalso):
    sesion_a = _nuevo_cliente(settings, correo)
    sesion_b = _nuevo_cliente(settings, correo)
    token_a = _token(sesion_a.get("/contacto/").text)
    sesion_b.get("/contacto/")
    datos = {**CONTACTO, "csrf_token": token_a}
    assert (
        sesion_b.post("/contacto/", data=datos, follow_redirects=False).status_code
        == 403
    )
    assert correo.enviados == []


def test_post_con_token_valido_envia_con_smtp_falso(
    cliente_formularios, correo: CorreoFalso
):
    pagina = cliente_formularios.get("/contacto/")
    token = _token(pagina.text)
    datos = {**CONTACTO, "csrf_token": token}
    respuesta = cliente_formularios.post(
        "/contacto/", data=datos, follow_redirects=False
    )
    assert respuesta.status_code == 303
    assert len(correo.enviados) == 1


def test_422_vuelve_a_mostrar_un_token_valido(cliente_formularios, correo: CorreoFalso):
    token = _token(cliente_formularios.get("/contacto/").text)
    datos = {**CONTACTO, "email": "no-es-correo", "csrf_token": token}
    respuesta = cliente_formularios.post(
        "/contacto/", data=datos, follow_redirects=False
    )
    assert respuesta.status_code == 422
    nuevo = TOKEN.search(respuesta.text)
    assert nuevo is not None
    datos_corregidos = {**CONTACTO, "csrf_token": nuevo.group(1)}
    assert (
        cliente_formularios.post(
            "/contacto/", data=datos_corregidos, follow_redirects=False
        ).status_code
        == 303
    )


def test_token_no_se_guarda_en_disco(cliente_formularios, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cliente_formularios.get("/contacto/")
    assert list(tmp_path.iterdir()) == []
