# SPDX-License-Identifier: AGPL-3.0-or-later
"""El ExecStart de la unidad no revela el servidor y conserva los flags de proxy."""

from src.infrastructure.config.settings import RAIZ

UNIDAD = RAIZ / "deploy" / "madygraf-web.service"


def _exec_start() -> str:
    lineas = [l for l in UNIDAD.read_text().splitlines() if l.startswith("ExecStart=")]
    assert len(lineas) == 1
    return lineas[0]


def test_uvicorn_no_envia_cabecera_server():
    assert "--no-server-header" in _exec_start().split()


def test_uvicorn_no_escribe_log_de_acceso():
    # El log de acceso de uvicorn llevaría IP y ruta de cada petición al journal. Los logs de acceso
    # quedan en Apache; la app solo registra eventos de formularios, sin IP ni cuerpo.
    assert "--no-access-log" in _exec_start().split()


def test_uvicorn_conserva_loopback_y_flags_de_proxy():
    flags = _exec_start().split()
    assert "--host" in flags and flags[flags.index("--host") + 1] == "127.0.0.1"
    assert "--proxy-headers" in flags
    assert "--forwarded-allow-ips=127.0.0.1" in flags


def test_unidad_permite_escribir_solo_el_directorio_del_contador():
    # Con ProtectSystem=strict, sin ReadWritePaths el contador no podría escribir. El `-` evita que la
    # unidad falle al arrancar si el directorio aún no existe.
    lineas = [l for l in UNIDAD.read_text().splitlines() if l.startswith("ReadWritePaths=")]
    assert lineas == ["ReadWritePaths=-/var/lib/madygraf-web"]
    assert "ProtectSystem=strict" in UNIDAD.read_text()
