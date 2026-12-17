# SPDX-License-Identifier: AGPL-3.0-or-later
"""POST de formularios: solo del mismo sitio (Origin / Sec-Fetch-Site) y con Content-Length declarado."""

import re

import pytest

CONTACTO = {
    "nombre": "Ana Pérez",
    "email": "ana@example.com",
    "telefono": "",
    "mensaje": "Hola, quisiera información.",
}
TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')
RUTA = "/contacto/"
SITIO = "https://ejemplo.test"  # base_url de settings_para


def _token(cliente) -> str:
    encontrado = TOKEN.search(cliente.get(RUTA).text)
    assert encontrado is not None, "el formulario no trae csrf_token"
    return encontrado.group(1)


def _post(cliente, headers: dict | None = None):
    datos = {**CONTACTO, "csrf_token": _token(cliente)}
    return cliente.post(RUTA, data=datos, headers=headers or {}, follow_redirects=False)


def test_post_del_mismo_origen_se_procesa(cliente_formularios, correo):
    respuesta = _post(
        cliente_formularios, {"Origin": SITIO, "Sec-Fetch-Site": "same-origin"}
    )
    assert respuesta.status_code == 303
    assert len(correo.enviados) == 1


def test_post_sin_origin_ni_fetch_metadata_se_procesa(cliente_formularios):
    # Clientes sin cabeceras de navegador (y los tests existentes) siguen funcionando.
    assert _post(cliente_formularios).status_code == 303


def test_origin_de_otro_sitio_responde_403(cliente_formularios, correo):
    respuesta = _post(cliente_formularios, {"Origin": "https://atacante.test"})
    assert respuesta.status_code == 403
    assert correo.enviados == []


@pytest.mark.parametrize(
    "origen", ["null", "https://ejemplo.test.atacante.test", "http://ejemplo.test"]
)
def test_origin_no_exacto_responde_403(cliente_formularios, correo, origen):
    assert _post(cliente_formularios, {"Origin": origen}).status_code == 403
    assert correo.enviados == []


def test_sec_fetch_site_cross_site_responde_403(cliente_formularios, correo):
    respuesta = _post(cliente_formularios, {"Sec-Fetch-Site": "cross-site"})
    assert respuesta.status_code == 403
    assert correo.enviados == []


def test_sec_fetch_site_same_site_responde_403(cliente_formularios, correo):
    # Otro subdominio del mismo dominio registrable (p. ej. juegoteca.madygraf.com) tampoco puede enviar.
    respuesta = _post(cliente_formularios, {"Sec-Fetch-Site": "same-site"})
    assert respuesta.status_code == 403
    assert correo.enviados == []


def test_cuerpo_sin_content_length_responde_411(cliente_formularios, correo):
    datos = f"nombre=Ana&email=ana%40example.com&mensaje=hola&csrf_token={_token(cliente_formularios)}"

    def fragmentos():
        yield datos.encode()

    respuesta = cliente_formularios.post(
        RUTA,
        content=fragmentos(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert respuesta.status_code == 411
    assert correo.enviados == []
