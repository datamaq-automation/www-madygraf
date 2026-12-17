# SPDX-License-Identifier: AGPL-3.0-or-later
"""Caso de uso de publicación: decide qué responde cada ruta.

Las reglas fijas (410 para /prize* y páginas excluidas, 404 para WordPress y `.php`) van primero.
Después, redirecciones de slugs viejos, spam de forma general (410, solo si la ruta no es página ni nota
publicada), barra final (301) y contenido publicado. Un slug desconocido que no es spam sigue en 404.
No conoce HTTP: devuelve una `Resolucion` que la capa de infraestructura traduce.
"""

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from src.domain.contenido import (
    ArchivoRedirecciones,
    Contenido,
    Nota,
    Pagina,
    normalizar_ruta,
)

PREFIJO_GONE = "/prize"
# Páginas del sitio viejo que no se publican: 410 y no redirigen a la portada (decisión del dueño, 22/10/2026).
RUTAS_GONE = frozenset({"/clientes", "/hacete-socio", "/talleres", "/support-madygraf"})
PREFIJOS_NO_ENCONTRADA = (
    "/wp-admin",
    "/wp-includes",
    "/wp-json",
    "/wp-login",
    "/wp-signup",
    "/wp-cron",
    "/wp-config",
    "/wp-content/plugins",
    "/wp-content/themes",
    "/xmlrpc",
    "/phpmyadmin",
    "/cgi-bin",
    "/vendor/",
)
# Portada de WordPress en `.php`: la URL ya no existe y no se redirige a la portada (un 301 ahí sería soft 404).
RUTAS_INDEX_PHP_GONE = frozenset({"/index.php", "/index.php/"})
# Segmento que empieza con punto (.env, .git, .aws, .ssh): nunca contenido. `.well-known` queda afuera.
PATRON_SEGMENTO_OCULTO = re.compile(r"(?:^|/)\.(?!well-known(?:/|$))")
PATRON_PHP = re.compile(r"\.php(?:/|$)")
PATRON_VARIAS_BARRAS = re.compile(r"/{2,}")
CARACTERES_PROHIBIDOS = re.compile(r"[\\\x00-\x1f\x7f]")
# Spam que llega en la query (Googlebot lo reintenta): `/index.php?prize/N`, `/?//prize/N`, `/?prize%2FN`.
PATRON_QUERY_PRIZE = re.compile(r"(?:/|%2F)*prize(?:/|%2F)", re.IGNORECASE)
# Spam de la portada: `/?xxxxx/a123456.html`, con letra opcional antes de los dígitos (hasta 7 en los logs)
# y barras finales opcionales. Solo vale en la raíz; en otras rutas no cambia nada.
PATRON_QUERY_SPAM_RAIZ = re.compile(r"[A-Za-z]+/[A-Za-z]?\d+\.html/*")
# Páginas inyectadas de la red de casinos y apuestas: `/<slug>-NNNNNN`. Un solo segmento, en minúsculas.
PATRON_SPAM_SLUG = re.compile(r"/[a-z0-9-]+-\d{6}/?")
# Rutas viejas de WordPress de un segmento que ya no existen (archivo por año, categorías, autores).
RUTAS_WP_GONE = frozenset({"/2026", "/category", "/author"})
PREFIJOS_WP_GONE = ("/category/", "/author/")
# Forma general del spam de primer nivel: un solo segmento, largo y con muchos guiones (casino, bonos y
# apuestas en varios idiomas). Página o nota publicada nunca cae aquí: el catálogo la chequea antes.
LARGO_MINIMO_SPAM = 25
GUIONES_MINIMOS_SPAM = 4
# Slugs de spam que no llegan a la forma general (tres guiones o menos), vistos en los logs de Googlebot.
SLUGS_SPAM_LISTADOS = frozenset(
    {
        "guencel-ve-guevenli-erisim",
        "use-iphone-ipad-android",
        "site-officiel-et-inscription",
        "403-verboten",
    }
)
# Fecha de archivo de WordPress (`/14-09-2026/`).
PATRON_FECHA_WP = re.compile(r"\d{1,2}-\d{1,2}-\d{4}")
# Adjuntos de WordPress de un año que el export del sitio viejo no tiene (llega hasta 2020).
# Si el archivo no existe en static/, es spam: 410. Los que existen se sirven antes de llegar aquí.
PATRON_ADJUNTO_SPAM = re.compile(r"/wp-content/uploads/(\d{4})/")
ANIO_ADJUNTO_SPAM = 2026


class TipoResolucion(StrEnum):
    PAGINA = "pagina"
    NOTA = "nota"
    REDIRECCION = "redireccion"
    BARRA_FINAL = "barra_final"
    GONE = "gone"
    NO_ENCONTRADA = "no_encontrada"


@dataclass(frozen=True)
class Resolucion:
    tipo: TipoResolucion
    destino: str | None = None
    pagina: Pagina | None = None
    nota: Nota | None = None


@dataclass(frozen=True)
class EntradaSitemap:
    ruta: str
    fecha: date | None = None


def es_spam_query(ruta: str, query: str) -> bool:
    """Query de spam conocida que se responde 410, con la query cruda (sin decodificar).

    `prize/...` vale en cualquier ruta, con o sin barras. El patrón de la raíz solo en `/`.
    """
    if PATRON_QUERY_PRIZE.match(query):
        return True
    return ruta == "/" and PATRON_QUERY_SPAM_RAIZ.fullmatch(query) is not None


def es_spam_slug(ruta: str) -> bool:
    """Slugs de spam conocidos y rutas viejas de WordPress: 410. Recibe la ruta en minúsculas."""
    if PATRON_SPAM_SLUG.fullmatch(ruta):
        return True
    return normalizar_ruta(ruta) in RUTAS_WP_GONE or ruta.startswith(PREFIJOS_WP_GONE)


def es_spam_general(ruta: str) -> bool:
    """Spam reconocible por la forma de la ruta, sin mirar el contenido publicado.

    Cubre: slugs de un segmento largos y con muchos guiones, la lista corta de `SLUGS_SPAM_LISTADOS`,
    `.../feed`, la fecha de archivo de WordPress y `/tag/<etiqueta>` cuando la etiqueta es spam (contiene
    "casino" o tiene la forma general). Las barras finales repetidas dan igual. Un `/tag/prensa/` sigue en 404.
    No decide sobre páginas ni notas publicadas: eso lo chequea el catálogo antes de llamarla.
    """
    minuscula = ruta.lower().strip("/")
    if not minuscula:
        return False
    if minuscula.endswith("/feed") or PATRON_FECHA_WP.fullmatch(minuscula):
        return True
    if minuscula.startswith("tag/"):
        etiqueta = minuscula[len("tag/") :]
        return "casino" in etiqueta or _forma_spam(etiqueta)
    if "/" in minuscula:
        return False
    return _forma_spam(minuscula)


def _forma_spam(slug: str) -> bool:
    """Slug de un segmento en la lista corta o con la forma general (largo y con muchos guiones)."""
    if slug in SLUGS_SPAM_LISTADOS:
        return True
    return len(slug) >= LARGO_MINIMO_SPAM and slug.count("-") >= GUIONES_MINIMOS_SPAM


def es_adjunto_spam(ruta: str) -> bool:
    """Adjunto de WordPress de un año posterior al export del sitio viejo. Vale solo si no existe el archivo."""
    coincidencia = PATRON_ADJUNTO_SPAM.match(ruta.lower())
    return coincidencia is not None and int(coincidencia.group(1)) >= ANIO_ADJUNTO_SPAM


def _regla_fija(ruta: str) -> TipoResolucion | None:
    """Respuestas fijas que no dependen del contenido. Sin distinguir mayúsculas."""
    minuscula = ruta.lower()
    if minuscula.startswith(PREFIJO_GONE) or normalizar_ruta(minuscula) in RUTAS_GONE:
        return TipoResolucion.GONE
    if es_spam_slug(minuscula):
        return TipoResolucion.GONE
    if minuscula in RUTAS_INDEX_PHP_GONE:
        return TipoResolucion.GONE
    if (
        minuscula.startswith(PREFIJOS_NO_ENCONTRADA)
        or PATRON_PHP.search(minuscula)
        or PATRON_SEGMENTO_OCULTO.search(minuscula)
    ):
        return TipoResolucion.NO_ENCONTRADA
    if es_adjunto_spam(minuscula):
        return TipoResolucion.GONE
    return None


class Catalogo:
    def __init__(
        self, contenido: Contenido, redirecciones: ArchivoRedirecciones
    ) -> None:
        self._paginas = {p.slug: p for p in contenido.paginas if p.publicado}
        self._inicio = next(p for p in contenido.paginas if p.inicio)
        self._notas = {n.slug: n for n in contenido.notas if n.publicado}
        self._redirecciones = {
            normalizar_ruta(r.desde): r.hacia for r in redirecciones.redirecciones
        }
        self._ids_wordpress = dict(redirecciones.wordpress_ids)

    def destino_por_id_wordpress(self, id_wp: int) -> str | None:
        """Destino de `?p=ID` de WordPress, o None si el ID no se migró."""
        return self._ids_wordpress.get(id_wp)

    def resolver(self, ruta: str) -> Resolucion:
        limpia = PATRON_VARIAS_BARRAS.sub("/", ruta) or "/"

        regla = _regla_fija(limpia)
        if regla is not None:
            return Resolucion(regla)
        if CARACTERES_PROHIBIDOS.search(limpia):
            return Resolucion(TipoResolucion.NO_ENCONTRADA)

        destino_redireccion = self._redirecciones.get(normalizar_ruta(limpia))
        if destino_redireccion is not None:
            return Resolucion(TipoResolucion.REDIRECCION, destino=destino_redireccion)

        # Spam de forma general (ver `es_spam_general`): antes de la barra final, para no redirigir spam.
        slug = limpia.strip("/")
        if slug not in self._paginas and slug not in self._notas and es_spam_general(limpia):
            return Resolucion(TipoResolucion.GONE)

        if limpia != "/" and not limpia.endswith("/"):
            ultimo_segmento = limpia.rsplit("/", 1)[-1]
            if "." not in ultimo_segmento:
                # Solo se redirige si la versión con barra existe: una ruta inexistente da 404 directo.
                if self.resolver(f"{limpia}/").tipo is TipoResolucion.NO_ENCONTRADA:
                    return Resolucion(TipoResolucion.NO_ENCONTRADA)
                return Resolucion(TipoResolucion.BARRA_FINAL, destino=f"{limpia}/")

        if limpia == "/":
            return Resolucion(TipoResolucion.PAGINA, pagina=self._inicio)

        segmentos = limpia.strip("/").split("/")
        if len(segmentos) == 1:
            slug = segmentos[0]
            pagina = self._paginas.get(slug)
            if pagina is not None and pagina.inicio:
                return Resolucion(TipoResolucion.REDIRECCION, destino="/")
            if pagina is not None:
                return Resolucion(TipoResolucion.PAGINA, pagina=pagina)
            nota = self._notas.get(slug)
            if nota is not None:
                return Resolucion(TipoResolucion.NOTA, nota=nota)

        return Resolucion(TipoResolucion.NO_ENCONTRADA)

    def paginas_en_menu(self) -> list[Pagina]:
        return sorted(
            (p for p in self._paginas.values() if p.en_menu and not p.inicio),
            key=lambda p: (p.orden, p.slug),
        )

    def pagina_publicada(self, slug: str) -> Pagina | None:
        """Página publicada por slug, o None si no existe o no está publicada."""
        return self._paginas.get(slug)

    def paginas_en_pie(self) -> list[Pagina]:
        return sorted(
            (p for p in self._paginas.values() if p.en_pie and not p.inicio),
            key=lambda p: (p.orden, p.slug),
        )

    def notas_publicadas(self) -> list[Nota]:
        return sorted(self._notas.values(), key=lambda n: n.fecha, reverse=True)

    def pagina_inicio(self) -> Pagina:
        return self._inicio

    def entradas_sitemap(self) -> list[EntradaSitemap]:
        entradas = [EntradaSitemap("/")]
        entradas += [
            EntradaSitemap(f"/{p.slug}/")
            for p in self._paginas.values()
            if not p.inicio
        ]
        entradas += [
            EntradaSitemap(f"/{n.slug}/", n.fecha) for n in self.notas_publicadas()
        ]
        return entradas
