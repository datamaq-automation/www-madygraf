# SPDX-License-Identifier: AGPL-3.0-or-later
"""Escape del contenido de origen y cabeceras de seguridad."""

import pytest


def test_html_crudo_del_origen_se_escapa(cliente):
    cuerpo = cliente.get("/nota-prueba/").text
    assert "<script>alert" not in cuerpo
    assert "&lt;script&gt;" in cuerpo
    assert "href=\"javascript" not in cuerpo


def test_cabeceras_de_seguridad_en_respuestas(cliente):
    respuesta = cliente.get("/")
    assert "default-src 'self'" in respuesta.headers["content-security-policy"]
    assert respuesta.headers["x-content-type-options"] == "nosniff"
    assert respuesta.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert respuesta.headers["x-frame-options"] == "DENY"


def test_error_no_se_indexa(cliente):
    respuesta = cliente.get("/prize/x")
    assert respuesta.headers["x-robots-tag"] == "noindex, nofollow"


CABECERAS_UNICAS = [
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "content-security-policy",
    "permissions-policy",
    "cross-origin-resource-policy",
]


def test_permissions_policy_deshabilita_las_funciones_que_el_sitio_no_usa(cliente):
    politica = cliente.get("/").headers["permissions-policy"]
    for funcion in ("camera", "microphone", "geolocation", "payment", "usb", "serial",
                    "accelerometer", "gyroscope", "magnetometer", "browsing-topics"):
        assert f"{funcion}=()" in politica, funcion


@pytest.mark.parametrize("ruta", ["/", "/static/css/main.css", "/prize/x", "/health"])
def test_recursos_solo_para_el_mismo_sitio(cliente, ruta):
    assert cliente.get(ruta).headers["cross-origin-resource-policy"] == "same-site"


@pytest.mark.parametrize(
    "ruta", ["/", "/prize/x", "/static/css/main.css", "/health", "/no-existe/"]
)
def test_cabeceras_de_seguridad_aparecen_una_sola_vez(cliente, ruta):
    respuesta = cliente.get(ruta)
    for nombre in CABECERAS_UNICAS:
        assert len(respuesta.headers.get_list(nombre)) == 1, (ruta, nombre)


def test_middleware_no_duplica_una_cabecera_que_ya_trae_la_respuesta():
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    from starlette.applications import Starlette
    from fastapi.testclient import TestClient

    from src.infrastructure.fastapi.cabeceras import CabecerasSeguridad

    async def vista(request):
        return PlainTextResponse("ok", headers={"X-Frame-Options": "SAMEORIGIN"})

    app = CabecerasSeguridad(Starlette(routes=[Route("/", vista)]))
    respuesta = TestClient(app).get("/")
    assert respuesta.headers.get_list("x-frame-options") == ["SAMEORIGIN"]
    assert len(respuesta.headers.get_list("x-content-type-options")) == 1
