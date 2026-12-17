# SPDX-License-Identifier: AGPL-3.0-or-later
"""410 para las páginas de spam de casinos y apuestas (`/<slug>-NNNNNN`) y para las rutas viejas de WordPress.

Los tests de no-colisión comparan la regla contra todos los slugs publicados (data/) y del sitio viejo
(legacy/, si está en la copia de trabajo) y contra las rutas de la app. Si un slug legítimo cae en la regla, falla.
"""

import json

import pytest
import yaml

from src.application.catalogo import es_spam_slug
from src.infrastructure.config.settings import RAIZ

SPAM_REALES = [
    "/goxbet-bonusy-aktualni-propozitsii-ta-pravila-vikoristannya-268720",
    "/golden-panda-connexion-et-acces-compte-sans-erreurs-260986",
    "/service-client-nine-casino-ce-que-lon-peut-attendre-115253",
    "/beton-tehnichna-pidtrimka-kanali-zvyazku-shvidkist-vidpovidi-126225",
    "/2026",
]

RUTAS_WP_VIEJAS = ["/2026", "/category", "/author", "/category/algo", "/author/ana/", "/Category/"]

RUTAS_DE_LA_APP = [
    "/",
    "/health",
    "/salud",
    "/robots.txt",
    "/sitemap.xml",
    "/static/css/main.css",
    "/contacto/",
    "/cotizacion/",
    "/emergencia/",
    "/api",
    "/config",
    "/.config",
    "/favicon.ico",
    "/images",
]


@pytest.mark.parametrize("ruta", SPAM_REALES)
def test_slugs_de_spam_responden_410(cliente, ruta):
    assert cliente.get(ruta, follow_redirects=False).status_code == 410
    assert cliente.get(ruta + "/", follow_redirects=False).status_code == 410


@pytest.mark.parametrize("ruta", RUTAS_WP_VIEJAS)
def test_rutas_viejas_de_wordpress_responden_410(cliente, ruta):
    assert cliente.get(ruta, follow_redirects=False).status_code == 410


@pytest.mark.parametrize("ruta", RUTAS_DE_LA_APP)
def test_la_regla_no_toca_las_rutas_de_la_app(ruta):
    assert not es_spam_slug(ruta.lower())


def _slugs_de_data() -> set[str]:
    slugs = set()
    for archivo in (RAIZ / "data" / "content").rglob("*.yml"):
        datos = yaml.safe_load(archivo.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and "slug" in datos:
            slugs.add(str(datos["slug"]))
    return slugs


def _slugs_de_legacy() -> set[str]:
    archivo = RAIZ / "legacy" / "contenido.jsonl"
    if not archivo.exists():
        pytest.skip("legacy/ no está en la copia de trabajo")
    slugs = set()
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        if linea.strip():
            slug = json.loads(linea).get("slug")
            if slug:
                slugs.add(str(slug))
    return slugs


def test_ningun_slug_publicado_cae_en_la_regla():
    slugs = _slugs_de_data()
    assert slugs, "no se encontraron slugs en data/content"
    colisiones = [s for s in slugs if es_spam_slug(f"/{s}") or es_spam_slug(f"/{s}/")]
    assert colisiones == []


def test_ningun_slug_del_sitio_viejo_cae_en_la_regla():
    colisiones = [
        s for s in _slugs_de_legacy() if es_spam_slug(f"/{s.lower()}") or es_spam_slug(f"/{s.lower()}/")
    ]
    assert colisiones == []
