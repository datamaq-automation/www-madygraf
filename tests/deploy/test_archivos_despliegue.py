# SPDX-License-Identifier: AGPL-3.0-or-later
"""Coherencia entre los archivos de despliegue: nombres, rutas, puerto y configuración de la app.
Si alguien cambia un nombre en un archivo y no en los otros, esta prueba falla."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.infrastructure.config.settings import Settings

RAIZ_REPO = Path(__file__).resolve().parents[2]
DEPLOY = RAIZ_REPO / "deploy"
INSTALADOR = "/usr/local/sbin/madygraf-install"
WRAPPER = "/usr/local/sbin/deploy-madygraf-ssh-wrapper"
INCOMING = "/var/lib/deploy-madygraf/incoming"
RAIZ_SERVIDOR = "/opt/www-madygraf"
PUERTO = "8010"
UNIDAD = "madygraf-web.service"


def _leer(nombre: str) -> str:
    return (DEPLOY / nombre).read_text(encoding="utf-8")


def _claves(nombre: str) -> dict[str, str]:
    valores: dict[str, str] = {}
    for linea in _leer(nombre).splitlines():
        if linea.strip() and not linea.lstrip().startswith("#"):
            clave, _, valor = linea.partition("=")
            valores[clave.strip()] = valor.strip()
    return valores


def test_nombres_del_instalador_son_los_mismos_en_todos_los_archivos() -> None:
    assert INSTALADOR in _leer("wrapper-ssh.sh")
    assert INSTALADOR in _leer("authorized_keys.ejemplo")
    assert INSTALADOR in _leer("sudoers.ejemplo")
    assert WRAPPER in _leer("authorized_keys.ejemplo")
    assert INCOMING in _leer("wrapper-ssh.sh")
    assert INCOMING in _leer("authorized_keys.ejemplo")
    assert INCOMING in _leer("instalar.env.ejemplo")


def test_cuenta_de_despliegue_es_deploy_madygraf() -> None:
    assert "deploy-madygraf ALL=(root) NOPASSWD:" in _leer("sudoers.ejemplo")
    assert "Defaults:deploy-madygraf env_reset" in _leer("sudoers.ejemplo")
    assert "madypack" not in " ".join(
        _leer(n)
        for n in ("wrapper-ssh.sh", "authorized_keys.ejemplo", "sudoers.ejemplo")
    )


def test_unidad_escucha_solo_en_loopback_y_en_el_puerto_del_runbook() -> None:
    unidad = _leer("madygraf-web.service")
    exec_start = next(l for l in unidad.splitlines() if l.startswith("ExecStart="))
    assert f"--host 127.0.0.1 --port {PUERTO}" in exec_start
    assert "0.0.0.0" not in unidad
    # El puerto del instalador y el de la unidad no pueden divergir.
    assert _claves("instalar.env.ejemplo")["MADY_PUERTO"] == PUERTO


def test_unidad_arranca_desde_el_enlace_current_con_venv_compartido() -> None:
    unidad = _leer("madygraf-web.service")
    assert f"WorkingDirectory={RAIZ_SERVIDOR}/current" in unidad
    assert f"ExecStart={RAIZ_SERVIDOR}/venv/bin/python -m uvicorn " in unidad
    claves = _claves("instalar.env.ejemplo")
    assert claves["MADY_RAIZ"] == RAIZ_SERVIDOR
    assert claves["MADY_SERVICIO"] == UNIDAD
    assert f"{RAIZ_SERVIDOR}/venv" in unidad


def test_unidad_corre_con_la_cuenta_de_la_app_y_se_endurece() -> None:
    unidad = _leer("madygraf-web.service")
    assert "User=madygraf-app" in unidad
    assert "Group=madygraf-app" in unidad
    assert "User=deploy-madygraf" not in unidad
    for linea in ("NoNewPrivileges=true", "ProtectSystem=strict", "ProtectHome=true"):
        assert linea in unidad


def test_unidad_no_tiene_secretos_ni_smtp() -> None:
    texto = _leer("madygraf-web.service")
    assert "SMTP" not in texto
    assert "EnvironmentFile=/etc/www-madygraf/madygraf.env" in texto


def test_instalar_env_solo_tiene_claves_que_el_instalador_lee() -> None:
    usadas = set(re.findall(r"MADY_[A-Z_]+", _leer("instalar.sh")))
    for clave in _claves("instalar.env.ejemplo"):
        assert clave in usadas, f"{clave} no lo lee instalar.sh"


def test_instalar_env_no_tiene_secretos() -> None:
    # Solo se miran las claves: los comentarios pueden decir "sin secretos".
    for clave in _claves("instalar.env.ejemplo"):
        for palabra in ("PASSWORD", "SECRET", "SMTP", "TOKEN", "CLAVE"):
            assert palabra not in clave.upper()


def test_madygraf_env_ejemplo_no_tiene_smtp_y_arranca_con_formularios_apagados(
    monkeypatch,
) -> None:
    claves = _claves("madygraf.env.ejemplo")
    assert not [c for c in claves if c.startswith("SMTP_")]
    assert claves == {
        "SITE_BASE_URL": "https://madygraf.com",
        "FORMULARIOS_HABILITADOS": "false",
    }
    for clave, valor in claves.items():
        monkeypatch.setenv(clave, valor)
    for variable in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "SMTP_TO"):
        monkeypatch.delenv(variable, raising=False)
    settings = Settings.desde_entorno()
    assert settings.formularios_habilitados is False
    assert settings.smtp_host is None


@pytest.mark.parametrize("archivo", ["instalar.env.ejemplo", "madygraf.env.ejemplo"])
def test_ejemplos_de_configuracion_no_traen_rutas_de_madypack(archivo: str) -> None:
    assert "madypack" not in _leer(archivo).lower()
