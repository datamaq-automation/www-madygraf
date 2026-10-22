"""FORMULARIOS_HABILITADOS: apagado por defecto, valor inválido no arranca, y 503 con mantenimiento."""

import re

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.app import create_app
from tests.conftest import CorreoFalso, settings_para

CONTACTO = {"nombre": "Ana Pérez", "email": "ana@example.com", "mensaje": "Hola"}


@pytest.fixture
def correo_apagado() -> CorreoFalso:
    return CorreoFalso()


@pytest.fixture
def cliente_apagado(settings, correo_apagado):
    apagados = settings_para(settings.directorio_contenido, settings.archivo_redirecciones, formularios_habilitados=False)
    return TestClient(create_app(apagados, correo=correo_apagado, limitador=LimitadorPorIP()))


@pytest.mark.parametrize("ruta", ["/contacto/", "/cotizacion/", "/emergencia/"])
def test_apagados_get_responde_503_con_mantenimiento(cliente_apagado, ruta):
    respuesta = cliente_apagado.get(ruta, follow_redirects=False)
    assert respuesta.status_code == 503
    assert "en mantenimiento" in respuesta.text
    assert 'name="mensaje"' not in respuesta.text and 'name="nombre"' not in respuesta.text
    assert respuesta.headers["retry-after"] == "3600"
    assert respuesta.headers["cache-control"] == "no-store"


def test_apagados_post_responde_503_y_no_envia(cliente_apagado, correo_apagado):
    respuesta = cliente_apagado.post("/contacto/", data=CONTACTO, follow_redirects=False)
    assert respuesta.status_code == 503
    assert "en mantenimiento" in respuesta.text
    assert correo_apagado.enviados == []


def test_apagados_no_altera_el_resto_del_sitio(cliente_apagado):
    assert cliente_apagado.get("/").status_code == 200
    assert cliente_apagado.get("/prize/x").status_code == 410
    assert cliente_apagado.get("/wp-login.php").status_code == 404


def test_habilitados_sirve_el_formulario(settings, correo_apagado):
    encendidos = settings_para(settings.directorio_contenido, settings.archivo_redirecciones, formularios_habilitados=True)
    cliente = TestClient(create_app(encendidos, correo=correo_apagado, limitador=LimitadorPorIP()))
    assert cliente.get("/contacto/").status_code == 200
    pagina = cliente.get("/contacto/")
    token = re.search(r'name="csrf_token" value="([^"]+)"', pagina.text).group(1)
    assert cliente.post("/contacto/", data={**CONTACTO, "csrf_token": token}, follow_redirects=False).status_code == 303
    assert len(correo_apagado.enviados) == 1


def test_por_defecto_los_formularios_estan_apagados(monkeypatch):
    monkeypatch.delenv("FORMULARIOS_HABILITADOS", raising=False)
    assert Settings.desde_entorno().formularios_habilitados is False


@pytest.mark.parametrize("valor,esperado", [("true", True), ("false", False)])
def test_valores_validos(monkeypatch, valor, esperado):
    monkeypatch.setenv("FORMULARIOS_HABILITADOS", valor)
    assert Settings.desde_entorno().formularios_habilitados is esperado


@pytest.mark.parametrize("valor", ["TRUE", "True", "1", "si", "yes", "", " true"])
def test_valor_invalido_impide_arrancar(monkeypatch, valor):
    monkeypatch.setenv("FORMULARIOS_HABILITADOS", valor)
    with pytest.raises(ValueError, match="FORMULARIOS_HABILITADOS"):
        Settings.desde_entorno()
