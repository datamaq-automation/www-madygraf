# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cookie CSRF con flag Secure según COOKIE_SECURE: true por defecto, false solo en desarrollo HTTP."""

import dataclasses
import re

import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.app import create_app
from tests.conftest import CorreoFalso

FLAG_SECURE = re.compile(r";\s*secure\b", re.IGNORECASE)


def _cookie_csrf(settings: Settings) -> str:
    cliente = TestClient(
        create_app(settings, correo=CorreoFalso(), limitador=LimitadorPorIP())
    )
    respuesta = cliente.get("/contacto/")
    assert respuesta.status_code == 200
    cookies = respuesta.headers.get_list("set-cookie")
    csrf = [c for c in cookies if c.startswith("madygraf_csrf=")]
    assert len(csrf) == 1, "debe emitirse exactamente una cookie CSRF"
    return csrf[0]


def test_con_cookie_secure_true_la_cookie_lleva_flag_secure(settings):
    cookie = _cookie_csrf(dataclasses.replace(settings, cookie_secure=True))
    assert FLAG_SECURE.search(cookie), cookie
    # Lo que ya tenía no cambia.
    assert "HttpOnly" in cookie
    assert "samesite=strict" in cookie.lower()


def test_con_cookie_secure_false_la_cookie_no_lleva_flag_secure(settings):
    cookie = _cookie_csrf(dataclasses.replace(settings, cookie_secure=False))
    assert not FLAG_SECURE.search(cookie), cookie
    assert "HttpOnly" in cookie


def test_por_defecto_la_configuracion_exige_cookie_secure(monkeypatch):
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    assert Settings.desde_entorno().cookie_secure is True


def test_variable_cookie_secure_false_desactiva_el_flag(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "false")
    assert Settings.desde_entorno().cookie_secure is False


def test_variable_cookie_secure_invalida_no_arranca(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "si")
    with pytest.raises(ValueError, match="COOKIE_SECURE"):
        Settings.desde_entorno()
