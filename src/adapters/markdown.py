# SPDX-License-Identifier: AGPL-3.0-or-later
"""Renderiza el cuerpo de páginas y notas a HTML con escape.

HTML crudo desactivado: una etiqueta del origen se muestra como texto, no se ejecuta.
Los enlaces `javascript:` y similares los descarta markdown-it. Sin linkify, para no
convertir texto en enlaces que el origen no marcó.

Las imágenes locales de `/static/` salen con width, height y carga diferida, para evitar
saltos de diseño. Las que no se pueden medir salen igual, sin dimensiones.
"""

from functools import lru_cache
from pathlib import Path

from markdown_it import MarkdownIt

from src.adapters.dimensiones_imagen import dimensiones

DIRECTORIO_ESTATICOS = Path(__file__).resolve().parents[2] / "static"
PREFIJO_ESTATICOS = "/static/"

_MARKDOWN = MarkdownIt(
    "commonmark", {"html": False, "linkify": False, "typographer": False}
)


def _ruta_local(src: str) -> Path | None:
    if not src.startswith(PREFIJO_ESTATICOS) or ".." in src or "\\" in src:
        return None
    ruta = (DIRECTORIO_ESTATICOS / src[len(PREFIJO_ESTATICOS):]).resolve()
    if DIRECTORIO_ESTATICOS.resolve() not in ruta.parents:
        return None
    return ruta


@lru_cache(maxsize=256)
def atributos_dimensiones(src: str) -> str:
    """` width="W" height="H"` de una imagen local de /static/ (para las plantillas); vacío si no se puede medir."""
    ruta = _ruta_local(src)
    medidas = dimensiones(ruta) if ruta is not None else None
    return f' width="{medidas[0]}" height="{medidas[1]}"' if medidas is not None else ""


_IMAGEN_BASE = _MARKDOWN.renderer.rules["image"]


def _imagen(self, tokens, idx, options, env):
    token = tokens[idx]
    token.attrSet("loading", "lazy")
    token.attrSet("decoding", "async")
    ruta = _ruta_local(str(token.attrGet("src") or ""))
    medidas = dimensiones(ruta) if ruta is not None else None
    if medidas is not None:
        token.attrSet("width", str(medidas[0]))
        token.attrSet("height", str(medidas[1]))
    return _IMAGEN_BASE(tokens, idx, options, env)


_MARKDOWN.add_render_rule("image", _imagen)


@lru_cache(maxsize=512)
def renderizar_markdown(texto: str) -> str:
    return _MARKDOWN.render(texto)
