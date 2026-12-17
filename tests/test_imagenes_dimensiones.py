# SPDX-License-Identifier: AGPL-3.0-or-later
"""Las imágenes del contenido declaran width/height para evitar saltos de diseño."""
import struct
import zlib

from src.adapters.dimensiones_imagen import dimensiones
from src.adapters.markdown import renderizar_markdown


def _png(ancho: int, alto: int) -> bytes:
    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    cabecera = struct.pack(">IIBBBBB", ancho, alto, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", cabecera) + trozo(b"IEND", b"")


def test_lee_dimensiones_de_png(tmp_path):
    archivo = tmp_path / "a.png"
    archivo.write_bytes(_png(30, 20))
    assert dimensiones(archivo) == (30, 20)


def test_lee_dimensiones_de_jpeg(tmp_path):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, 40, 60, 1) + b"\x01\x11\x00"
    archivo = tmp_path / "a.jpg"
    archivo.write_bytes(b"\xff\xd8" + sof)
    assert dimensiones(archivo) == (60, 40)


def test_archivo_inexistente_o_dañado_da_none(tmp_path):
    assert dimensiones(tmp_path / "no.jpg") is None
    malo = tmp_path / "malo.jpg"
    malo.write_bytes(b"\xff\xd8\xff")
    assert dimensiones(malo) is None


def test_imagen_markdown_real_lleva_dimensiones_y_lazy():
    html = renderizar_markdown("![Registro](/static/uploads/2015/11/photoMG-23.jpg)")
    assert 'loading="lazy"' in html
    assert 'width="' in html and 'height="' in html


def test_imagen_fuera_de_static_no_lee_archivos():
    html = renderizar_markdown("![x](/static/../../etc/passwd)")
    assert "width=" not in html
    html = renderizar_markdown("![x](https://otro.test/a.jpg)")
    assert "width=" not in html
