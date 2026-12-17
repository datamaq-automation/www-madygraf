# SPDX-License-Identifier: AGPL-3.0-or-later
"""Commit desplegado. El paquete trae un archivo VERSION en la raíz del release, escrito por el
flujo de despliegue. Si falta o no tiene un commit de 40 hexadecimales, la app dice "desconocida"."""

import hashlib
import re
from pathlib import Path

DESCONOCIDA = "desconocida"
PATRON_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def leer_commit(archivo: Path) -> str:
    try:
        valor = archivo.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return DESCONOCIDA
    return valor if PATRON_COMMIT.match(valor) else DESCONOCIDA


def version_estaticos(commit: str) -> str:
    """Sufijo `?v=` para CSS y JS: cambia con cada release y no revela el commit.
    Sin commit conocido devuelve "" (la URL queda sin versión)."""
    if commit == DESCONOCIDA:
        return ""
    return "?v=" + hashlib.sha256(commit.encode()).hexdigest()[:10]
