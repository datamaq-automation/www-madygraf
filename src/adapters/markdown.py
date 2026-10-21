"""Renderiza el cuerpo de páginas y notas a HTML con escape.

HTML crudo desactivado: una etiqueta del origen se muestra como texto, no se ejecuta.
Los enlaces `javascript:` y similares los descarta markdown-it. Sin linkify, para no
convertir texto en enlaces que el origen no marcó.
"""

from functools import lru_cache

from markdown_it import MarkdownIt

_MARKDOWN = MarkdownIt(
    "commonmark", {"html": False, "linkify": False, "typographer": False}
)


@lru_cache(maxsize=512)
def renderizar_markdown(texto: str) -> str:
    return _MARKDOWN.render(texto)
