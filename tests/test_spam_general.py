# SPDX-License-Identifier: AGPL-3.0-or-later
"""Spam de casinos y apuestas por forma de la ruta: 410, sin que una ruta legítima caiga en la regla.

Tres grupos: (1) spam visto en Googlebot (23 pedidos del 23/11 y muestras del 21 y 22/11) → 410;
(2) rutas legítimas y rutas dudosas que no deben pasar a 410 → 404, 200 o 301; (3) control de falsos
positivos contra los slugs publicados (data/) y los del sitio viejo (legacy/, si está en la copia de trabajo).
"""

import json

import pytest
import yaml
from fastapi.testclient import TestClient

from src.application.catalogo import es_adjunto_spam, es_spam_general
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para

SPAM_HOY_23_11 = [
    "/wilds-can-be-build-and-you-may-trigger-fascinating-victories-from-the-starburst-slot-by-the-netent/",
    "/while-ok-with-much-time-dry-extends-to-possess-a-go-within-big-upside-you-will-most-certainly-want-it/",
    "/trusted-instant-win-casino-a-guide-to-winning-big-online/",
    "/the-ultimate-guide-to-slots-strategy-tips-tricks-and-strategies-for-success/",
    "/the-amazing-casino-golden-tiger-sign-up-hulk-casino-slot-games-on-line-for-free-enjoy-playtech-game/",
    "/ruletka-gra-turniej-najbardziej-popularna-gra-kasynowa/",
    "/roulette-bonuses-usa-premium-a-comprehensive-review/",
    "/probabilidades-da-roleta-pagamento-instantaneo-um-guia-completo/",
    "/por-eso-empezando-desde-gambing-portugal-sugerimos-aceptar-desplazandolo-hacia-el-pelo-requerir-las-bonos-sin-deposito/",
    "/personal-video-game-mobile-only-headings-and-you-will-real-time-agent-online-game-are-other-advantages//",
    "/moonwin-casino-is-rated-3-8-out-of-5-in-2026-4-bonuses-2//",
    "/maryland-gambling-sites-2026-md-online-casinos-chicken-road/",
    "/key-questions-to-consider-before-using-playfina-casino-bonus/",
    "/guencel-ve-guevenli-erisim/",
    "/free-bonuses-await-claim-the-best-online-casino-offers-for/",
    "/enjoy-pokies-and-you-may-earn/",
    "/decouvrez-les-meilleurs-casinos-en-ligne-pour-joueurs-suisses-guide-des-bonus-et/",
    "/casino-high-rtp-slots-2026-a-comprehensive-guide/",
    "/better-pa-web-based-casinos-2026-pa-gambling-establishment/",
    "/aurora-denver-recreational-cannabis-dispensaries//",
    "/analyse-complete-high-fly-bets-fr-pour-optimiser//",
    "/2025-yil-uchun-royxatdan-otish-bonuslar-va-oynalar-bilan//",
    "/2025-yil-uchun-royxatdan-otish-bonuslar-va-oynalar-bilan/",
]

SPAM_21_22_11 = [
    "/h1-kak-organizovat-malen-kuiu-posidelki-doma-h1/",
    "/mucchio-live-in-dealer-dal-acuto-i-migliori-verso-giochi//",
    "/cesa-lahko-pricakujete-od-najnovejsih-igric-na-playamo/feed/",
    "/tag/bruno-casino-online///",
    "/14-09-2026/",
    "/403-verboten/",
    "/use-iphone-ipad-android/",
    "/site-officiel-et-inscription/",
    # Percent-encoded: Starlette entrega la ruta decodificada; la regla compara la forma decodificada.
    "/%D0%BC%D0%BE%D0%B1%D1%96%D0%BB%D1%8C%D0%BD%D0%B8%D0%B9-%D0%BA%D0%B0%D0%B7%D0%B8%D0%BD%D0%BE-%D0%BE%D0%BD%D0%BB%D0%B0%D0%B9%D0%BD-%D0%B1%D0%BE%D0%BD%D1%83%D1%81%D1%8B-2/",
]

# Adjuntos de un año posterior al export viejo: 410 si el archivo no existe (el de 2026 no existe en static/).
ADJUNTO_SPAM = "/wp-content/uploads/2026/09/premium-mystake-united-kingdom.jpg"

# Rutas que NO deben pasar a 410. Las de imagen viejas no existen en static/ y quedan en 404 (decisión pendiente).
NO_410_CON_ESTADO_ESPERADO = [
    ("/servicios/almacenamiento-de-papel/", 200),  # 301 manual a /almacenamiento-de-papel/ (data/redirects.yml)
    ("/wp-content/uploads/2015/11/UBA-madygraf-922x430.jpg", 404),
    ("/wp-content/uploads/2015/11/wendy-600x430.jpg", 404),
    ("/wp-content/uploads/2018/12/madygraf-01-1030x687.jpg", 404),
    ("/wp-content/uploads/2018/12/wendy-goldman-madygraf01-1068x430.jpg", 404),
    ("/favicon.ico", 404),
    ("/apple-app-site-association", 404),
    ("/contacto-de-ventas-madygraf/", 404),
    ("/tag/prensa/", 404),
    ("/feed/", 404),
    ("/", 200),
]


@pytest.fixture(scope="module")
def cliente_real() -> TestClient:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(create_app(settings))


def _slugs_publicados() -> list[str]:
    slugs = []
    for archivo in (RAIZ / "data" / "content").rglob("*.yml"):
        datos = yaml.safe_load(archivo.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and datos.get("publicado") and "slug" in datos:
            slugs.append(str(datos["slug"]))
    return slugs


def _slugs_legacy() -> list[str]:
    archivo = RAIZ / "legacy" / "contenido.jsonl"
    if not archivo.exists():
        pytest.skip("legacy/ no está en la copia de trabajo")
    return [
        str(json.loads(linea)["slug"])
        for linea in archivo.read_text(encoding="utf-8").splitlines()
        if linea.strip() and json.loads(linea).get("slug")
    ]


@pytest.mark.parametrize("ruta", SPAM_HOY_23_11 + SPAM_21_22_11)
def test_spam_visto_en_googlebot_responde_410(cliente_real, ruta):
    assert cliente_real.get(ruta, follow_redirects=False).status_code == 410


def test_adjunto_de_2026_inexistente_responde_410(cliente_real):
    assert cliente_real.get(ADJUNTO_SPAM, follow_redirects=False).status_code == 410
    assert es_adjunto_spam(ADJUNTO_SPAM)


@pytest.mark.parametrize("ruta,esperado", NO_410_CON_ESTADO_ESPERADO)
def test_rutas_dudosas_no_pasan_a_410(cliente_real, ruta, esperado):
    # Estado final, siguiendo barras finales: /apple-app-site-association → 301 → 404.
    assert cliente_real.get(ruta, follow_redirects=True).status_code == esperado


@pytest.mark.parametrize("slug", _slugs_publicados())
def test_paginas_y_notas_publicadas_siguen_respondiendo(cliente_real, slug):
    for ruta in (f"/{slug}", f"/{slug}/"):
        respuesta = cliente_real.get(ruta, follow_redirects=False)
        assert respuesta.status_code in (200, 301), ruta


@pytest.mark.parametrize("ruta", ["/politica-privacidad/", "/wp-sitemap.xml"])
def test_redirecciones_de_wordpress_siguen_vigentes(cliente_real, ruta):
    assert cliente_real.get(ruta, follow_redirects=False).status_code == 301


def test_slugs_del_sitio_viejo_no_migrados_no_caen_en_la_forma_general():
    # Las notas viejas que sí están publicadas (wendy-goldman, un-anticapitalismo, expropiacion-rr) caen en la
    # forma general, pero el catálogo las resuelve antes: lo cubre test_paginas_y_notas_publicadas_siguen_respondiendo.
    publicados = set(_slugs_publicados())
    colisiones = [
        s
        for s in _slugs_legacy()
        if s not in publicados and (es_spam_general(f"/{s}") or es_spam_general(f"/{s}/"))
    ]
    assert colisiones == []


def test_adjuntos_del_export_viejo_no_son_spam():
    # El export viejo llega hasta 2020: ningún adjunto de esos años cae en la regla.
    assert not es_adjunto_spam("/wp-content/uploads/2020/12/x.jpg")
    assert not es_adjunto_spam("/wp-content/uploads/2018/12/madygraf-01-1030x687.jpg")
