"""Commit desplegado. El paquete trae un archivo VERSION en la raíz del release, escrito por el
flujo de despliegue. Si falta o no tiene un commit de 40 hexadecimales, la app dice "desconocida"."""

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
