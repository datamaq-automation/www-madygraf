# SPDX-License-Identifier: AGPL-3.0-or-later
"""GET /salud: el commit solo para el instalador (loopback sin X-Forwarded-For). Por el proxy, solo estado."""
import dataclasses

from fastapi.testclient import TestClient
from starlette.requests import Request

from src.infrastructure.config.settings import Settings
from src.infrastructure.config.version import DESCONOCIDA, leer_commit
from src.infrastructure.fastapi.app import create_app
from src.infrastructure.fastapi.rutas import es_consulta_local
from tests.conftest import settings_para

A = "a" * 40


def _app(settings: Settings, archivo_version):
    con_version = dataclasses.replace(settings, archivo_version=archivo_version)
    return create_app(con_version)


def _cliente(settings: Settings, archivo_version) -> TestClient:
    return TestClient(_app(settings, archivo_version))


class _DesdeIP:
    """Envoltorio ASGI: fija la IP del cliente, como lo haría uvicorn."""

    def __init__(self, app, ip: str) -> None:
        self._app = app
        self._ip = ip

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            scope = {**scope, "client": (self._ip, 40000)}
        await self._app(scope, receive, send)


def _cliente_desde(app, ip: str, cabeceras: dict | None = None) -> TestClient:
    return TestClient(_DesdeIP(app, ip), headers=cabeceras or {})


def _version(tmp_path, contenido: str):
    version = tmp_path / "VERSION"
    version.write_text(contenido, encoding="utf-8")
    return version


def test_loopback_recibe_el_commit_del_archivo_version(settings, tmp_path):
    cliente = _cliente_desde(_app(settings, _version(tmp_path, A + "\n")), "127.0.0.1")
    assert cliente.get("/salud").json() == {"estado": "ok", "commit": A}


def test_loopback_sin_archivo_version_dice_desconocida(settings, tmp_path):
    cliente = _cliente_desde(_app(settings, tmp_path / "no-existe"), "127.0.0.1")
    assert cliente.get("/salud").json() == {"estado": "ok", "commit": DESCONOCIDA}


def test_cliente_publico_no_recibe_el_commit(settings, tmp_path):
    respuesta = _cliente(settings, _version(tmp_path, A)).get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_loopback_por_proxy_no_recibe_el_commit(settings, tmp_path):
    cliente = _cliente_desde(
        _app(settings, _version(tmp_path, A)), "127.0.0.1", {"X-Forwarded-For": "203.0.113.7"}
    )
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_version_que_no_es_un_commit_no_se_expone(settings, tmp_path):
    cliente = _cliente_desde(_app(settings, _version(tmp_path, "bash; id\n")), "127.0.0.1")
    assert cliente.get("/salud").json() == {"estado": "ok", "commit": DESCONOCIDA}


def test_leer_commit_rechaza_mayusculas_y_longitud_incorrecta(tmp_path):
    for contenido in ["A" * 40, "a" * 39, "a" * 41, ""]:
        assert leer_commit(_version(tmp_path, contenido)) == DESCONOCIDA


def test_salud_no_es_capturada_por_el_catch_all(settings, tmp_path):
    respuesta = _cliente(settings, _version(tmp_path, A)).get("/salud")
    assert respuesta.headers["content-type"].startswith("application/json")


def test_es_consulta_local_solo_loopback_sin_xff():
    def pedido(ip, cabeceras=()):
        return Request({"type": "http", "client": (ip, 1), "headers": list(cabeceras)})

    assert es_consulta_local(pedido("127.0.0.1"))
    assert es_consulta_local(pedido("::1"))
    assert not es_consulta_local(pedido("203.0.113.7"))
    assert not es_consulta_local(pedido("127.0.0.1", [(b"x-forwarded-for", b"203.0.113.7")]))
