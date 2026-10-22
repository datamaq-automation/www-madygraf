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
        assert (RAIZ / entrada["hacia"].lstrip("/")).is_file(), entrada["hacia"]
