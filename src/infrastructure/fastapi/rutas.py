# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rutas HTTP: health, sitemap y el despacho de contenido.

Todo lo que no es `/health`, `/salud`, `/sitemap.xml` o `/static/` pasa por `Catalogo.resolver`.
"""

import unicodedata
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from src.adapters.markdown import renderizar_markdown
from src.application.catalogo import Catalogo, TipoResolucion, es_spam_query

METODOS_CONTENIDO = frozenset({"GET", "HEAD"})
METODOS_ATENDIDOS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
PREFIJO_ADJUNTOS = "/wp-content/uploads/"
# Solo lo que el navegador muestra como dato: nada ejecutable (ni html, js, php ni svg, que puede traer script).
EXTENSIONES_ADJUNTOS = frozenset({".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf"})


def es_adjunto_permitido(nombre: str) -> bool:
    """Extensión de la lista permitida, sin distinguir mayúsculas. `x.php.jpg` sí vale: termina en .jpg."""
    return PurePosixPath(nombre.lower()).suffix in EXTENSIONES_ADJUNTOS

# Parámetros de búsqueda y de consulta de WordPress: el sitio nuevo no los replica, así que responden 404
# (no 200 con la portada). `?p=ID` migrado se redirige antes; un `p` sin mapear cae aquí.
CLAVES_WORDPRESS = frozenset(
    {
        "s",
        "author",
        "page_id",
        "xmlrpc",
        "p",
        "cat",
        "tag",
        "feed",
        "attachment_id",
        "m",
        "paged",
        "cpage",
        "replytocom",
        "preview",
        "pagename",
        "name",
        "year",
        "monthnum",
    }
)


# Sondeos de bots: rutas de WordPress, scripts, secretos y respaldos. Responden con cuerpo mínimo, sin plantilla.
PREFIJOS_SONDEO = ("/wp-", "/prize", "/xmlrpc", "/cgi-bin", "/phpmyadmin", "/vendor/", "/.")
EXTENSIONES_SONDEO = frozenset(
    {".php", ".asp", ".aspx", ".jsp", ".cgi", ".env", ".sql", ".bak", ".old", ".zip", ".tar", ".gz", ".rar", ".git", ".ini", ".log"}
)
MENSAJES_MINIMOS = {404: "Not Found", 410: "Gone"}


def es_sondeo(ruta: str) -> bool:
    minuscula = ruta.lower()
    return minuscula.startswith(PREFIJOS_SONDEO) or (
        PurePosixPath(minuscula).suffix in EXTENSIONES_SONDEO
    )


def datos_seo(
    base_url: str, ruta: str, titulo: str, descripcion: str, tipo: str
) -> dict[str, str]:
    """Canonical y Open Graph de una página o nota publicada: URL absoluta con el origen público."""
    return {
        "url": f"{base_url}{ruta}",
        "titulo": f"{titulo} · Madygraf",
        "descripcion": descripcion,
        "tipo": tipo,
    }


def _error(
    plantillas: Jinja2Templates, request: Request, codigo: int, mensaje: str
) -> HTMLResponse | Response:
    # Un sondeo no necesita la página con menú y pie: cuerpo mínimo, sin plantilla.
    if es_sondeo(request.url.path):
        return Response(
            MENSAJES_MINIMOS.get(codigo, "Error"),
            status_code=codigo,
            media_type="text/plain",
            headers={"X-Robots-Tag": "noindex, nofollow"},
        )
    respuesta = plantillas.TemplateResponse(
        request,
        "errores/error.html",
        {"codigo": codigo, "mensaje": mensaje},
        status_code=codigo,
    )
    # Las páginas de error no deben indexarse ni quedar en caché pública.
    respuesta.headers["X-Robots-Tag"] = "noindex, nofollow"
    return respuesta


def es_consulta_local(request: Request) -> bool:
    """Loopback sin X-Forwarded-For: el instalador. Lo que llega por el proxy público lleva XFF."""
    cliente = request.client.host if request.client else ""
    return cliente in {"127.0.0.1", "::1"} and "x-forwarded-for" not in request.headers


def _adjunto(ruta: str, directorio: Path) -> Path | None:
    """Archivo migrado de WordPress en su ruta original. Nunca sale de `directorio`."""
    if not ruta.startswith(PREFIJO_ADJUNTOS):
        return None
    # Los archivos están en NFC; un enlace viejo puede venir en NFD ("Cata\u0301logo"). Ambas formas valen.
    nombre = unicodedata.normalize("NFC", ruta[len(PREFIJO_ADJUNTOS) :])
    if not es_adjunto_permitido(nombre):
        return None
    base = directorio.resolve()
    try:
        candidato = (base / nombre).resolve()
        if candidato.is_file() and candidato.is_relative_to(base):
            return candidato
    except (OSError, ValueError):
        return None
    return None


def registrar_rutas(
    app: FastAPI,
    catalogo: Catalogo,
    plantillas: Jinja2Templates,
    base_url: str,
    commit: str,
    directorio_adjuntos: Path,
) -> None:
    @app.get("/health", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"estado": "ok"}

    # Lo consulta el instalador de despliegue por loopback: ahí responde el commit activo.
    # Por el proxy público no se expone: Apache manda X-Forwarded-For y el cliente deja de ser loopback.
    @app.get("/salud", include_in_schema=False)
    def salud(request: Request) -> dict[str, str]:
        if es_consulta_local(request):
            return {"estado": "ok", "commit": commit}
        return {"estado": "ok"}

    @app.get("/robots.txt", include_in_schema=False)
    def robots() -> Response:
        cuerpo = (
            "User-agent: *\n"
            "Allow: /\n"
            "\n"
            f"Sitemap: {base_url}/sitemap.xml\n"
        )
        return Response(content=cuerpo, media_type="text/plain")

    @app.get("/sitemap.xml", include_in_schema=False)
    def sitemap() -> Response:
        cuerpo = plantillas.get_template("sitemap.xml").render(
            entradas=catalogo.entradas_sitemap(), base_url=base_url
        )
        return Response(content=cuerpo, media_type="application/xml")

    @app.api_route("/{ruta:path}", methods=METODOS_ATENDIDOS, include_in_schema=False)
    def despachar(request: Request) -> Response:
        # Spam en la query (prize/N, o la firma de la portada): 410 antes que cualquier otra regla.
        if es_spam_query(request.url.path, request.url.query):
            return _error(
                plantillas, request, 410, "Este contenido ya no está disponible."
            )
        if request.method in METODOS_CONTENIDO:
            adjunto = _adjunto(request.url.path, directorio_adjuntos)
            if adjunto is not None:
                return FileResponse(adjunto)
            id_wp = request.query_params.get("p", "")
            if id_wp.isdigit():
                destino = catalogo.destino_por_id_wordpress(int(id_wp))
                if destino is not None:
                    return RedirectResponse(destino, status_code=301)
        resolucion = catalogo.resolver(request.url.path)

        # El 410 manda sobre la query: /prize/?s=x es spam conocido, no una búsqueda de WordPress.
        if resolucion.tipo is TipoResolucion.GONE:
            return _error(
                plantillas, request, 410, "Este contenido ya no está disponible."
            )
        if request.method in METODOS_CONTENIDO and CLAVES_WORDPRESS.intersection(
            request.query_params
        ):
            return _error(
                plantillas, request, 404, "No encontramos la página que buscás."
            )
        if resolucion.tipo is TipoResolucion.NO_ENCONTRADA:
            return _error(
                plantillas, request, 404, "No encontramos la página que buscás."
            )
        if resolucion.tipo is TipoResolucion.REDIRECCION:
            return RedirectResponse(resolucion.destino or "/", status_code=301)
        if resolucion.tipo is TipoResolucion.BARRA_FINAL:
            query = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(f"{resolucion.destino}{query}", status_code=301)

        if request.method not in METODOS_CONTENIDO:
            return Response(status_code=405, headers={"Allow": "GET, HEAD"})

        contexto = {"menu": catalogo.paginas_en_menu()}
        if resolucion.tipo is TipoResolucion.PAGINA and resolucion.pagina is not None:
            pagina = resolucion.pagina
            ruta_canonica = "/" if pagina.inicio else f"/{pagina.slug}/"
            return plantillas.TemplateResponse(
                request,
                "paginas/pagina.html",
                {
                    **contexto,
                    "pagina": pagina,
                    "cuerpo_html": renderizar_markdown(pagina.cuerpo),
                    "seo": datos_seo(
                        base_url, ruta_canonica, pagina.titulo, pagina.descripcion, "website"
                    ),
                },
            )
        if resolucion.tipo is TipoResolucion.NOTA and resolucion.nota is not None:
            nota = resolucion.nota
            return plantillas.TemplateResponse(
                request,
                "notas/nota.html",
                {
                    **contexto,
                    "nota": nota,
                    "cuerpo_html": renderizar_markdown(nota.cuerpo),
                    "seo": datos_seo(
                        base_url, f"/{nota.slug}/", nota.titulo, nota.descripcion, "article"
                    ),
                },
            )
        return _error(plantillas, request, 404, "No encontramos la página que buscás.")
