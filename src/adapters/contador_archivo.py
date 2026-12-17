# SPDX-License-Identifier: AGPL-3.0-or-later
"""Escritura atómica y lectura del archivo del contador (formularios.json).

Escribe en un temporal del mismo directorio y lo renombra: el lector nunca ve un archivo a medio escribir.
Modo 0640. Si el directorio no existe o no hay permiso, la excepción sube y la capa de aplicación la ignora.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

MODO = 0o640


def escribir_atomico(ruta: Path, datos: dict) -> None:
    temporal = ruta.with_name(f".{ruta.name}.{os.getpid()}.tmp")
    contenido = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    descriptor = os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, MODO)
    try:
        with os.fdopen(descriptor, "wb") as archivo:
            archivo.write(contenido)
            archivo.flush()
            os.fsync(archivo.fileno())
        os.chmod(temporal, MODO)  # el umask podría haber quitado bits
        os.replace(temporal, ruta)
    except BaseException:
        try:
            os.unlink(temporal)
        except OSError:
            pass
        raise


def leer(ruta: Path) -> dict | None:
    """El contenido si el archivo existe y es JSON válido; si no, None (el contador empieza vacío)."""
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
