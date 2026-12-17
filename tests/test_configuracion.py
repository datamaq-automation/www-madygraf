# SPDX-License-Identifier: AGPL-3.0-or-later
"""Variables de entorno SMTP: la contraseña nunca aparece en el repr."""

import pytest

from src.infrastructure.config.settings import Settings


def test_contrasena_smtp_no_aparece_en_repr(monkeypatch):
    monkeypatch.setenv("SMTP_PASSWORD", "contrasena-de-prueba")
    settings = Settings.desde_entorno()
    assert settings.smtp_password == "contrasena-de-prueba"
    assert "contrasena-de-prueba" not in repr(settings)


def test_puerto_smtp_invalido_impide_arrancar(monkeypatch):
    monkeypatch.setenv("SMTP_PORT", "no-es-puerto")
    with pytest.raises(ValueError, match="SMTP_PORT"):
        Settings.desde_entorno()


def test_smtp_sin_variables_queda_sin_configurar(monkeypatch):
    for variable in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "SMTP_TO"):
        monkeypatch.delenv(variable, raising=False)
    settings = Settings.desde_entorno()
    assert settings.smtp_host is None
    assert settings.smtp_port == 587


def test_site_base_url_es_obligatoria(monkeypatch):
    monkeypatch.delenv("SITE_BASE_URL", raising=False)
    with pytest.raises(ValueError, match="SITE_BASE_URL es obligatoria"):
        Settings.desde_entorno()


def test_site_base_url_vacia_no_arranca(monkeypatch):
    monkeypatch.setenv("SITE_BASE_URL", "")
    with pytest.raises(ValueError, match="SITE_BASE_URL es obligatoria"):
        Settings.desde_entorno()


def test_site_base_url_se_toma_del_entorno_sin_barra_final(monkeypatch):
    monkeypatch.setenv("SITE_BASE_URL", "https://madygraf.com/")
    assert Settings.desde_entorno().base_url == "https://madygraf.com"
