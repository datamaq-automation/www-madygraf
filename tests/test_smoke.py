# SPDX-License-Identifier: AGPL-3.0-or-later
"""scripts/smoke.sh: SMOKE_HOST se manda como cabecera Host (con curl simulado, sin red)."""
import os
import subprocess

import pytest

from src.infrastructure.config.settings import RAIZ

SMOKE = RAIZ / "scripts" / "smoke.sh"
CURL_FALSO = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$REGISTRO_CURL"
echo 200
"""


@pytest.fixture
def curl_falso(tmp_path):
    shim = tmp_path / "bin"
    shim.mkdir()
    curl = shim / "curl"
    curl.write_text(CURL_FALSO, encoding="utf-8")
    curl.chmod(0o755)
    registro = tmp_path / "registro.txt"
    return shim, registro


def _correr(curl_falso, **extra):
    shim, registro = curl_falso
    entorno = {
        "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}",
        "REGISTRO_CURL": str(registro),
        "SMOKE_SIN_SMTP": "1",
        **extra,
    }
    resultado = subprocess.run(
        ["bash", str(SMOKE), "http://127.0.0.1:8010"],
        env=entorno,
        capture_output=True,
        text=True,
        timeout=60,
    )
    lineas = registro.read_text(encoding="utf-8").splitlines() if registro.exists() else []
    return resultado, lineas


def test_smoke_host_manda_la_cabecera_en_todas_las_peticiones(curl_falso):
    _, llamadas = _correr(curl_falso, SMOKE_HOST="madygraf.com")
    assert len(llamadas) == 7
    assert all("-H Host: madygraf.com" in linea for linea in llamadas)


def test_sin_smoke_host_no_manda_cabecera_host(curl_falso):
    _, llamadas = _correr(curl_falso)
    assert len(llamadas) == 7
    assert not any("Host:" in linea for linea in llamadas)


def test_smoke_host_invalido_no_llega_a_curl(curl_falso):
    resultado, llamadas = _correr(curl_falso, SMOKE_HOST="evil.com\r\nX: y")
    assert resultado.returncode == 2
    assert "SMOKE_HOST inválido" in resultado.stderr
    assert llamadas == []
