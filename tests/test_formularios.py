# SPDX-License-Identifier: AGPL-3.0-or-later
"""Formularios de contacto, cotización y emergencia (SMTP falso, sin disco)."""

import builtins
import re
import logging

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.fastapi.app import create_app
from tests.conftest import RAIZ, CorreoFalso, settings_para

CONTACTO = {
    "nombre": "Ana Pérez",
    "email": "ana@example.com",
    "telefono": "+54 11 5555-1234",
    "mensaje": "Hola, quisiera información.",
}
COTIZACION = {
    "nombre": "Bruno Díaz",
    "email": "bruno@example.com",
    "telefono": "",
    "empresa": "Empresa Ficticia SA",
    "producto": "Bolsas de papel",
    "cantidad": "500",
    "mensaje": "",
}
EMERGENCIA = {
    "nombre": "Carla Gómez",
    "telefono": "+54 9 11 4444-5678",
    "ubicacion": "Ruta 9 km 40",
    "descripcion": "Pérdida de aceite en la máquina.",
}
FORMULARIOS = [
    ("/contacto/", CONTACTO, "contacto"),
    ("/cotizacion/", COTIZACION, "cotizacion"),
    ("/emergencia/", EMERGENCIA, "emergencia"),
]


_TOKEN_EN_FORMULARIO = re.compile(r'name="csrf_token" value="([^"]+)"')


def _post(cliente, ruta, data=None, **kwargs):
    """POST de formulario como lo haría el navegador: pide la página y reenvía su token."""
    if data is not None:
        pagina = cliente.get(ruta)
        token = _TOKEN_EN_FORMULARIO.search(pagina.text)
        assert token is not None, f"sin token en {ruta}"
        data = {**data, "csrf_token": token.group(1)}
    return cliente.post(ruta, data=data, **kwargs)


@pytest.mark.parametrize("ruta,datos,_", FORMULARIOS)
def test_get_muestra_campos_y_campo_trampa(cliente_formularios, ruta, datos, _):
    respuesta = cliente_formularios.get(ruta)
    assert respuesta.status_code == 200
    assert 'name="url_sitio"' in respuesta.text
    for campo in datos:
        assert f'name="{campo}"' in respuesta.text


@pytest.mark.parametrize("ruta,datos,_", FORMULARIOS)
def test_post_valido_envia_y_redirige_303(cliente_formularios, correo: CorreoFalso, ruta, datos, _):
    respuesta = _post(cliente_formularios, ruta, data=datos, follow_redirects=False)
    assert respuesta.status_code == 303
    assert respuesta.headers["location"] == f"{ruta}?enviado=1"
    assert len(correo.enviados) == 1
    envio = correo.enviados[0]
    assert "Formulario:" in envio["cuerpo"]
    assert datos["nombre"] in envio["cuerpo"]


def test_contacto_envia_responder_a_el_correo_del_visitante(cliente_formularios, correo):
    _post(cliente_formularios, "/contacto/", data=CONTACTO, follow_redirects=False)
    assert correo.enviados[0]["responder_a"] == "ana@example.com"
    assert correo.enviados[0]["asunto"] == "[Web Madygraf] Contacto"


def test_emergencia_no_tiene_correo_para_responder(cliente_formularios, correo):
    _post(cliente_formularios, "/emergencia/", data=EMERGENCIA, follow_redirects=False)
    assert correo.enviados[0]["responder_a"] is None


def test_get_con_enviado_muestra_confirmacion(cliente_formularios):
    respuesta = cliente_formularios.get("/contacto/?enviado=1")
    assert "Recibimos tu mensaje" in respuesta.text
    assert 'name="mensaje"' not in respuesta.text


def test_campo_trampa_responde_200_y_no_envia(cliente_formularios, correo):
    datos = {**CONTACTO, "url_sitio": "https://spam.example.test"}
    respuesta = _post(cliente_formularios, "/contacto/", data=datos, follow_redirects=False)
    assert respuesta.status_code == 200
    assert "Recibimos tu mensaje" in respuesta.text
    assert correo.enviados == []


def test_limite_de_cinco_envios_por_ip(cliente_formularios, correo):
    for _ in range(5):
        respuesta = _post(cliente_formularios, "/contacto/", data=CONTACTO, follow_redirects=False)
        assert respuesta.status_code == 303
    bloqueado = _post(cliente_formularios, "/contacto/", data=CONTACTO, follow_redirects=False)
    assert bloqueado.status_code == 429
    assert "Recibimos muchos envíos" in bloqueado.text
    assert len(correo.enviados) == 5


def test_limite_es_por_ip(settings, correo):
    limitador = LimitadorPorIP()
    cliente = TestClient(create_app(settings, correo=correo, limitador=limitador), client=("203.0.113.1", 1))
    for _ in range(5):
        _post(cliente, "/contacto/", data=CONTACTO, follow_redirects=False)
    otra_ip = TestClient(create_app(settings, correo=correo, limitador=limitador), client=("203.0.113.2", 1))
    assert _post(otra_ip, "/contacto/", data=CONTACTO, follow_redirects=False).status_code == 303


def test_email_invalido_responde_422_y_no_envia(cliente_formularios, correo):
    datos = {**CONTACTO, "email": "no-es-un-correo"}
    respuesta = _post(cliente_formularios, "/contacto/", data=datos, follow_redirects=False)
    assert respuesta.status_code == 422
    assert "Revisá este campo." in respuesta.text
    assert correo.enviados == []


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("nombre", "<b>Ana</b>"),
        ("mensaje", "<script>alert(1)</script>"),
        ("nombre", "Ana\nPérez"),
        ("mensaje", "x" * 2001),
        ("nombre", "A"),
        ("telefono", "abc"),
    ],
)
def test_campo_invalido_responde_422(cliente_formularios, correo, campo, valor):
    datos = {**CONTACTO, campo: valor}
    respuesta = _post(cliente_formularios, "/contacto/", data=datos, follow_redirects=False)
    assert respuesta.status_code == 422
    assert correo.enviados == []


def test_campo_obligatorio_faltante_responde_422(cliente_formularios, correo):
    datos = {k: v for k, v in CONTACTO.items() if k != "mensaje"}
    assert _post(cliente_formularios, "/contacto/", data=datos, follow_redirects=False).status_code == 422
    assert correo.enviados == []


def test_cuerpo_demasiado_grande_responde_413(cliente_formularios, correo):
    respuesta = _post(cliente_formularios, 
        "/contacto/",
        content=b"a=" + b"x" * 20_000,
        headers={"content-type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert respuesta.status_code == 413
    assert correo.enviados == []


def test_fallo_de_correo_responde_503_sin_datos_en_logs(settings, caplog):
    caplog.set_level(logging.INFO)
    cliente = TestClient(create_app(settings, correo=CorreoFalso(fallar=True), limitador=LimitadorPorIP()))
    respuesta = _post(cliente, "/contacto/", data=CONTACTO, follow_redirects=False)
    assert respuesta.status_code == 503
    assert "No pudimos enviar" in respuesta.text
    assert "Ana Pérez" not in caplog.text
    assert "ana@example.com" not in caplog.text
    assert "envio_fallido formulario=contacto" in caplog.text


def test_sin_smtp_configurado_responde_503(settings):
    cliente = TestClient(create_app(settings, limitador=LimitadorPorIP()))
    assert _post(cliente, "/contacto/", data=CONTACTO, follow_redirects=False).status_code == 503


def test_logs_de_exito_no_contienen_datos_personales(cliente_formularios, caplog):
    caplog.set_level(logging.INFO)
    _post(cliente_formularios, "/contacto/", data=CONTACTO, follow_redirects=False)
    assert "envio_correcto formulario=contacto" in caplog.text
    for dato in ("Ana Pérez", "ana@example.com", "+54 11 5555-1234", "Hola, quisiera"):
        assert dato not in caplog.text


def test_respuestas_de_formulario_no_se_cachean(cliente_formularios):
    respuesta = _post(cliente_formularios, "/contacto/", data=CONTACTO, follow_redirects=False)
    assert respuesta.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in respuesta.headers["content-security-policy"]


def _snapshot(raiz):
    excluidos = {"venv", ".git", "__pycache__", ".pytest_cache", "legacy"}
    estado = {}
    for ruta in raiz.rglob("*"):
        if excluidos & set(ruta.relative_to(raiz).parts) or not ruta.is_file():
            continue
        estado[str(ruta)] = (ruta.stat().st_size, ruta.stat().st_mtime_ns)
    return estado


def test_no_se_escribe_nada_en_disco(cliente_formularios, correo, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    antes = _snapshot(RAIZ)

    escrituras = []
    apertura_original = builtins.open

    def abrir_sin_escritura(archivo, modo="r", *args, **kwargs):
        if any(c in modo for c in "wax+"):
            escrituras.append((str(archivo), modo))
            raise AssertionError(f"escritura en disco durante el formulario: {archivo}")
        return apertura_original(archivo, modo, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", abrir_sin_escritura)
    try:
        assert _post(cliente_formularios, "/contacto/", data=CONTACTO, follow_redirects=False).status_code == 303
        assert _post(cliente_formularios, "/cotizacion/", data=COTIZACION, follow_redirects=False).status_code == 303
        assert _post(cliente_formularios, "/emergencia/", data=EMERGENCIA, follow_redirects=False).status_code == 303
    finally:
        monkeypatch.setattr(builtins, "open", apertura_original)

    assert escrituras == []
    assert list(tmp_path.iterdir()) == []
    assert _snapshot(RAIZ) == antes
    assert len(correo.enviados) == 3
