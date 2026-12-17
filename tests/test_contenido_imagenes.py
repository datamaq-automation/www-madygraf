# SPDX-License-Identifier: AGPL-3.0-or-later
"""Imágenes y redirecciones de imágenes: los archivos referenciados existen en static/."""

import re

import yaml

from src.adapters.repositorio_yaml import cargar_contenido
from src.infrastructure.config.settings import RAIZ


def _textos_publicados():
    contenido = cargar_contenido(RAIZ / "data" / "content")
    return [p.cuerpo for p in contenido.paginas] + [n.cuerpo for n in contenido.notas]


def test_imagenes_referenciadas_existen_en_static():
    for texto in _textos_publicados():
        for ruta in re.findall(r"!\[[^\]]*\]\((/static/uploads/[^)]+)\)", texto):
            assert (RAIZ / ruta.lstrip("/")).is_file(), ruta


def test_redirecciones_viejas_de_imagenes_apuntan_a_archivos_existentes():
    import yaml

    datos = yaml.safe_load((RAIZ / "data" / "redirects.yml").read_text(encoding="utf-8"))
    for entrada in datos["redirecciones"]:
        if entrada["hacia"].startswith("/static/"):
            assert (RAIZ / entrada["hacia"].lstrip("/")).is_file(), entrada["hacia"]


def _imagenes_de_portadas():
    contenido = cargar_contenido(RAIZ / "data" / "content")
    for pagina in contenido.paginas:
        if pagina.portada is None:
            continue
        portada = pagina.portada
        yield from (portada.fondo, portada.servicios_fondo)
        yield from (socio.imagen for socio in portada.socios)


def test_imagenes_de_portadas_existen_en_static():
    for ruta in _imagenes_de_portadas():
        if ruta:
            assert (RAIZ / ruta.lstrip("/")).is_file(), ruta
