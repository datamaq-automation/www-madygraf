# SPDX-License-Identifier: AGPL-3.0-or-later
"""Las reglas de Apache de docs/CAMBIOS-SERVIDOR-DEVOPS.md no tocan rutas legítimas y sí cortan los sondeos."""

import re

import pytest
import yaml

from src.adapters.repositorio_yaml import cargar_contenido
from src.infrastructure.config.settings import RAIZ

DOC = RAIZ / "docs" / "CAMBIOS-SERVIDOR-DEVOPS.md"
LINEA = re.compile(r'^\s*RewriteRule\s+"([^"]+)"\s+-\s+\[([^\]]*)\]\s*$')


def _reglas() -> list[re.Pattern[str]]:
    reglas = []
    for linea in DOC.read_text().splitlines():
        m = LINEA.match(linea)
        if m:
            flags = m.group(2).split(",")
            assert "F" in flags
            reglas.append(re.compile(m.group(1), re.IGNORECASE if "NC" in flags else 0))
    return reglas


def _cortada(ruta: str) -> bool:
    return any(r.search(ruta) for r in _reglas())


def test_el_documento_trae_las_reglas():
    assert len(_reglas()) >= 7


def test_ninguna_ruta_legitima_queda_cortada():
    contenido = cargar_contenido(RAIZ / "data" / "content")
    rutas = ["/", "/salud", "/health", "/robots.txt", "/sitemap.xml", "/prize", "/prize/x", "/prize/?s=x"]
    rutas += [f"/{p.slug}/" for p in contenido.paginas] + [f"/{n.slug}/" for n in contenido.notas]
    adjuntos = [a for a in (RAIZ / "static").rglob("*") if a.is_file() and "uploads" in a.parts]
    assert len(adjuntos) > 100
    rutas += ["/" + a.relative_to(RAIZ / "static").as_posix() for a in adjuntos]
    for e in yaml.safe_load((RAIZ / "data" / "redirects.yml").read_text())["redirecciones"]:
        rutas += [e["desde"], e["hacia"]]
    rutas += ["/static/css/x.css", "/.well-known/security.txt"]
    cortadas = [r for r in rutas if _cortada(r)]
    assert cortadas == []


@pytest.mark.parametrize(
    "ruta",
    [
        "/wp-login.php", "/wp-admin/", "/wp-admin/install.php", "/wp-includes/js/jquery.js", "/wp-json/wp/v2/users",
        "/wp-content/plugins/x/a.js", "/wp-content/themes/x/s.css", "/xmlrpc.php", "/.env", "/.git/config",
        "/.aws/credentials", "/phpmyadmin/", "/phpMyAdmin/index.php", "/cgi-bin/x", "/vendor/phpunit/x.php",
        "/shell.php", "/a/b.php", "/x.php5", "/WP-LOGIN.PHP", "/wp-config.php",
    ],
)
def test_los_sondeos_quedan_cortados(ruta):
    assert _cortada(ruta)
