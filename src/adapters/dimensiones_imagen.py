# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee ancho y alto de JPEG y PNG locales leyendo solo la cabecera, sin dependencias.

Sirve para declarar width/height en las imágenes del contenido y evitar saltos de diseño (CLS).
Si el archivo no existe, no es JPEG/PNG o está dañado, devuelve None y la imagen se muestra igual.
"""

import struct
from pathlib import Path

MARCADORES_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
LIMITE_LECTURA = 1_000_000


def dimensiones(ruta: Path) -> tuple[int, int] | None:
    try:
        with ruta.open("rb") as archivo:
            datos = archivo.read(LIMITE_LECTURA)
    except OSError:
        return None
    if datos[:8] == b"\x89PNG\r\n\x1a\n" and len(datos) >= 24:
        ancho, alto = struct.unpack(">II", datos[16:24])
        return _valido(ancho, alto)
    if datos[:2] == b"\xff\xd8":
        return _jpeg(datos)
    return None


def _jpeg(datos: bytes) -> tuple[int, int] | None:
    i = 2
    while i + 9 < len(datos):
        if datos[i] != 0xFF:
            i += 1
            continue
        marcador = datos[i + 1]
        if marcador == 0xFF:
            i += 1
            continue
        if marcador in MARCADORES_SOF:
            alto, ancho = struct.unpack(">HH", datos[i + 5 : i + 9])
            return _valido(ancho, alto)
        if marcador in (0xD8, 0x01) or 0xD0 <= marcador <= 0xD7:
            i += 2
            continue
        (largo,) = struct.unpack(">H", datos[i + 2 : i + 4])
        i += 2 + largo
    return None


def _valido(ancho: int, alto: int) -> tuple[int, int] | None:
    return (ancho, alto) if 0 < ancho <= 20000 and 0 < alto <= 20000 else None
