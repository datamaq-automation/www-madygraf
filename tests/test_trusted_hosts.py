# SPDX-License-Identifier: AGPL-3.0-or-later
"""ALLOWED_HOSTS: lista vacía no filtra; con lista, un Host ajeno responde 400 antes de las rutas."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.app import create_app
from tests.conftest import CorreoFalso


def _cliente(settings: Settings, base_url: str = "http://testserver") -> TestClient:
    return TestClient(
        create_app(settings, correo=CorreoFalso(), limitador=LimitadorPorIP()),
        base_url=base_url,
    )


def test_lista_vacia_no_filtra_hosts(settings):
    assert settings.allowed_hosts == ()
    respuesta = _cliente(settings, "http://host-cualquiera.test").get("/health")
    assert respuesta.status_code == 200


def test_host_fuera_de_la_lista_responde_400(settings):
    configurada = dataclasses.replace(settings, allowed_hosts=("madygraf.com",))
    respuesta = _cliente(configurada, "http://atacante.test").get("/health")
    assert respuesta.status_code == 400


def test_host_permitido_responde_normal(settings):
    configurada = dataclasses.replace(settings, allowed_hosts=("madygraf.com",))
    respuesta = _cliente(configurada, "http://madygraf.com").get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_por_defecto_no_hay_hosts_configurados(monkeypatch):
    monkeypatch.delenv("ALLOWED_HOSTS", raising=False)
    assert Settings.desde_entorno().allowed_hosts == ()


def test_variable_se_parsea_en_minusculas_sin_vacios(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", " Madygraf.com, www.madygraf.com ,")
    assert Settings.desde_entorno().allowed_hosts == (
        "madygraf.com",
        "www.madygraf.com",
    )


@pytest.mark.parametrize(
    "valor", ["madygraf.com/ruta", "https://madygraf.com", "mady graf.com"]
)
def test_variable_con_formato_invalido_no_arranca(monkeypatch, valor):
    monkeypatch.setenv("ALLOWED_HOSTS", valor)
    with pytest.raises(ValueError, match="ALLOWED_HOSTS"):
        Settings.desde_entorno()
