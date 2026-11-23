"""Contenido real de data/ (migrado del sitio viejo). Las reglas del dueño quedan fijadas acá.

Estos tests leen data/, no tests/fixtures: el contenido real no entra en fixtures.
"""

import re

import pytest
from fastapi.testclient import TestClient

from src.adapters.repositorio_yaml import cargar_contenido
from src.infrastructure.config.settings import RAIZ, Settings
from src.infrastructure.fastapi.app import create_app

FORMULARIOS_RUTAS = {"/contacto/", "/cotizacion/", "/emergencia/"}
# politica-privacidad no está acá: su URL vieja es un 301 a politica-de-privacidad (ver test_redirecciones_wordpress).
PAGINAS_EXCLUIDAS = [
    "clientes",
    "hacete-socio",
    "talleres",
    "support-madygraf",
]
MARCAS_PROHIBIDAS = re.compile(
    r"<[a-zA-Z/!]|https?://|www\.|display\s*:|casino|apuest|jetsetspin|jotform|paypal|mpago|"
    r"facebook|vimeo|javascript:|data:",
    re.IGNORECASE,
)


@pytest.fixture(scope="module")
def cliente_real():
    return TestClient(create_app(Settings.desde_entorno()))


@pytest.fixture(scope="module")
def contenido_real():
    return cargar_contenido(RAIZ / "data" / "content")


def test_data_por_defecto_arranca_y_sirve_inicio(cliente_real):
    assert cliente_real.get("/").status_code == 200
    assert cliente_real.get("/prize/x").status_code == 410


@pytest.mark.parametrize("slug", PAGINAS_EXCLUIDAS)
def test_paginas_excluidas_responden_410(cliente_real, slug):
    assert cliente_real.get(f"/{slug}/", follow_redirects=False).status_code == 410


def test_paginas_excluidas_no_estan_en_menu_ni_sitemap(cliente_real, contenido_real):
    slugs = {p.slug for p in contenido_real.paginas}
    assert not slugs & set(PAGINAS_EXCLUIDAS)
    sitemap = cliente_real.get("/sitemap.xml").text
    for slug in PAGINAS_EXCLUIDAS:
        assert f"/{slug}/" not in sitemap
    menu = cliente_real.get("/").text
    for slug in PAGINAS_EXCLUIDAS:
        assert f'href="/{slug}/"' not in menu


def test_menu_tiene_los_seis_items_publicados_del_sitio_viejo(contenido_real):
    en_menu = sorted((p.orden, p.slug) for p in contenido_real.paginas if p.en_menu)
    assert [slug for _, slug in en_menu] == [
        "quienes-somos",
        "trayectoria",
        "preimpresion",
        "tecnologia",
        "novedades",
        "contactenos",
    ]


def test_ningun_texto_publicado_trae_marcas_de_spam_o_html(contenido_real):
    textos = [p.cuerpo for p in contenido_real.paginas] + [
        n.cuerpo for n in contenido_real.notas
    ]
    for texto in textos:
        # El único enlace externo permitido en el cuerpo es un video de Vimeo como texto (p. ej. Tecnología).
        sin_video = re.sub(r"\]\(https://vimeo\.com/[0-9]{1,20}\)", "]", texto)
        assert not MARCAS_PROHIBIDAS.search(sin_video), MARCAS_PROHIBIDAS.search(sin_video)


def test_enlaces_internos_del_contenido_resuelven(cliente_real, contenido_real):
    textos = [p.cuerpo for p in contenido_real.paginas] + [
        n.cuerpo for n in contenido_real.notas
    ]
    destinos = {m for t in textos for m in re.findall(r"\]\((/[^)]*)\)", t)}
    assert destinos, "debería haber enlaces internos"
    for destino in destinos:
        if destino.startswith("/static/"):
            continue  # archivos estáticos: los verifica tests/test_contenido_imagenes.py
        if destino in FORMULARIOS_RUTAS:
            # Por defecto los formularios están apagados (FORMULARIOS_HABILITADOS=false).
            respuesta = cliente_real.get(destino, follow_redirects=False)
            assert respuesta.status_code == 200, destino
            assert 'name="mensaje"' not in respuesta.text, destino  # apagado: sin formulario
            continue
        assert cliente_real.get(destino, follow_redirects=False).status_code in (
            200,
            301,
        ), destino


def test_politica_de_privacidad_es_borrador_visible_y_esta_en_el_pie(cliente_real):
    respuesta = cliente_real.get("/politica-de-privacidad/", follow_redirects=False)
    assert respuesta.status_code == 200
    assert "BORRADOR PENDIENTE DE REVISIÓN LEGAL" in respuesta.text
    # Datos ya publicados en el sitio (pie y página de contacto). Lo que falta queda marcado para el dueño.
    assert "[RAZÓN SOCIAL]" not in respuesta.text
    assert "MADYGRAF LTDA" in respuesta.text
    assert "[COMPLETAR" in respuesta.text
    pie = cliente_real.get("/", follow_redirects=False).text
    assert 'href="/politica-de-privacidad/"' in pie.split('<footer class="pie">')[1]


def test_politica_de_privacidad_no_esta_en_el_menu_principal(contenido_real):
    pagina = next(
        p for p in contenido_real.paginas if p.slug == "politica-de-privacidad"
    )
    assert pagina.en_pie and not pagina.en_menu


def test_notas_viven_en_la_raiz(cliente_real, contenido_real):
    for nota in contenido_real.notas:
        assert cliente_real.get(f"/{nota.slug}/").status_code == 200
        assert cliente_real.get(f"/notas/{nota.slug}/").status_code == 404
