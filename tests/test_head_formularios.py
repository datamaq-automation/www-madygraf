# SPDX-License-Identifier: AGPL-3.0-or-later
"""HEAD de las rutas de formularios: mismo status y cabeceras que GET, cuerpo vacío. POST sigue igual.

Antes, HEAD daba 404 en /contacto/, /cotizacion/ y /emergencia/ (solo GET estaba registrado), y un monitor
o `curl -I` veía un falso 404. Cada request usa un cliente nuevo para comparar GET y HEAD en igualdad de condiciones.
"""

import re

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import CorreoFalso, settings_para

RUTAS = ["/contacto/", "/cotizacion/", "/emergencia/"]
# La fecha cambia entre requests; el resto de las cabeceras tiene que ser idéntico.
CABECERAS_VARIABLES = {"date"}


def _cliente(settings, correo: CorreoFalso | None = None) -> TestClient:
    return TestClient(create_app(settings, correo=correo or CorreoFalso(), limitador=LimitadorPorIP()))


def _cabeceras_estables(respuesta) -> dict[str, str]:
    # La cookie de CSRF lleva un valor aleatorio por request: se compara nombre y atributos, no el valor.
    estables = {}
    for clave, valor in respuesta.headers.items():
        if clave in CABECERAS_VARIABLES:
            continue
        if clave == "set-cookie":
            valor = re.sub(r"^([^=]+)=[^;]*", r"\1=<valor>", valor)
        estables[clave] = valor
    return estables


@pytest.mark.parametrize("ruta", RUTAS)
def test_head_responde_igual_que_get(settings, ruta):
    get = _cliente(settings).get(ruta)
    head = _cliente(settings).head(ruta)
    assert get.status_code == 200
    assert head.status_code == get.status_code
    assert _cabeceras_estables(head) == _cabeceras_estables(get)


@pytest.mark.parametrize("ruta", RUTAS)
def test_head_no_trae_cuerpo(settings, ruta):
    assert _cliente(settings).head(ruta).content == b""


@pytest.mark.parametrize("ruta", RUTAS)
def test_head_no_envia_nada(settings, ruta):
    correo = CorreoFalso()
    _cliente(settings, correo).head(ruta)
    assert correo.enviados == []


@pytest.mark.parametrize("ruta", RUTAS)
def test_post_sin_token_sigue_responde_403_y_no_envia(settings, ruta):
    correo = CorreoFalso()
    respuesta = _cliente(settings, correo).post(ruta, data={"nombre": "Ana", "email": "ana@example.com"})
    assert respuesta.status_code == 403
    assert correo.enviados == []


@pytest.mark.parametrize("ruta", RUTAS)
def test_formularios_apagados_head_igual_que_get_y_post_503(settings, ruta):
    apagados = settings_para(
        settings.directorio_contenido, settings.archivo_redirecciones, formularios_habilitados=False
    )
    get = _cliente(apagados).get(ruta)
    head = _cliente(apagados).head(ruta)
    assert get.status_code == 200
    assert head.status_code == 200
    assert head.content == b""
    assert _cabeceras_estables(head) == _cabeceras_estables(get)
    assert _cliente(apagados).post(ruta, data={}).status_code == 503


@pytest.mark.parametrize("ruta", RUTAS)
def test_rutas_reales_head_y_get_responden_200(ruta):
    cliente = TestClient(
        create_app(settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml"), limitador=LimitadorPorIP())
    )
    assert cliente.get(ruta).status_code == 200
    assert cliente.head(ruta).status_code == 200
