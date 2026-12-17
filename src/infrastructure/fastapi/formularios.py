# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rutas de los formularios públicos: contacto, cotización y emergencia.

Flujo POST: campo trampa (200, sin enviar) → validación Pydantic (422) → límite por IP
(429) → envío (303 a la misma página con `?enviado=1`, o 503 si el correo falla).
Las respuestas de formulario no se cachean.
"""

from fastapi import FastAPI, Request
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from src.adapters.markdown import renderizar_markdown
from src.application.catalogo import Catalogo
from src.application.formularios import Resultado, ServicioFormularios
from src.domain.formularios import DEFINICIONES, DefinicionFormulario
from src.infrastructure.fastapi.csrf import (
    DURACION_COOKIE_SEGUNDOS,
    NOMBRE_CAMPO,
    NOMBRE_COOKIE,
    ProtectorCsrf,
)

TAMANO_MAXIMO_CUERPO = 16_384
CABECERAS_SIN_CACHE = {"Cache-Control": "no-store"}

MENSAJES = {
    "enviado": "Recibimos tu mensaje. Gracias.",
    "limite": "Recibimos muchos envíos desde tu conexión. Probá de nuevo más tarde.",
    "fallo": "No pudimos enviar tu mensaje en este momento. Probá de nuevo más tarde.",
    "tope_global": "Hoy se alcanzó el límite de envíos de este formulario. Probá mañana.",
    "tope_correo": "Ya recibimos varios envíos desde esa dirección de correo hoy. Probá mañana.",
}
MENSAJE_CAMPO = "Revisá este campo."


def _origen_de_mismo_sitio(request: Request, base_url: str) -> bool:
    """Rechaza un POST que no sea del mismo origen.

    Sec-Fetch-Site cross-site o same-site (otro subdominio, como juegoteca.madygraf.com) se rechaza: el formulario
    es relativo y el navegador manda same-origin. También se rechaza un Origin distinto del sitio público.
    """
    if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return False
    origen = request.headers.get("origin")
    return origen is None or origen == base_url


def _render(
    plantillas: Jinja2Templates,
    request: Request,
    catalogo: Catalogo,
    definicion: DefinicionFormulario,
    *,
    csrf_token: str,
    estado: str | None = None,
    valores: dict[str, str] | None = None,
    errores: dict[str, str] | None = None,
    status: int = 200,
) -> Response:
    return plantillas.TemplateResponse(
        request,
        "formularios/formulario.html",
        {
            "definicion": definicion,
            "menu": catalogo.paginas_en_menu(),
            "estado": estado,
            "mensaje_estado": MENSAJES.get(estado or ""),
            "valores": valores or {},
            "errores": errores or {},
            "csrf_token": csrf_token,
            "csrf_campo": NOMBRE_CAMPO,
        },
        status_code=status,
        headers=CABECERAS_SIN_CACHE,
    )


# Página con los medios de contacto que ya existen en el sitio (teléfono, horario).
PAGINA_CONTACTO = "contactenos"


def _pagina_sin_formulario(
    plantillas: Jinja2Templates,
    request: Request,
    catalogo: Catalogo,
    definicion: DefinicionFormulario,
    status: int,
) -> Response:
    """Formulario apagado: muestra el contacto existente, sin formulario. 200 en GET, 503 en POST."""
    pagina = catalogo.pagina_publicada(PAGINA_CONTACTO)
    cuerpo = renderizar_markdown(pagina.cuerpo) if pagina is not None else None
    cabeceras = {**CABECERAS_SIN_CACHE}
    if status == 503:
        cabeceras["Retry-After"] = "3600"
    return plantillas.TemplateResponse(
        request,
        "formularios/mantenimiento.html",
        {"definicion": definicion, "menu": catalogo.paginas_en_menu(), "cuerpo_contacto": cuerpo},
        status_code=status,
        headers=cabeceras,
    )


def _registrar(
    app: FastAPI,
    definicion: DefinicionFormulario,
    servicio: ServicioFormularios,
    plantillas: Jinja2Templates,
    catalogo: Catalogo,
    habilitado: bool,
    protector: ProtectorCsrf,
    cookie_secure: bool = True,
    base_url: str = "",
) -> None:
    if not habilitado:
        # Apagado por configuración: GET muestra el contacto existente (200) sin formulario;
        # POST responde 503 sin leer el cuerpo ni enviar nada.
        async def sin_formulario(request: Request) -> Response:
            status = 503 if request.method == "POST" else 200
            return _pagina_sin_formulario(plantillas, request, catalogo, definicion, status)

        app.add_api_route(
            definicion.ruta, sin_formulario, methods=["GET", "HEAD", "POST"], include_in_schema=False
        )
        return

    async def mostrar(request: Request) -> Response:
        enviado = request.query_params.get("enviado") == "1"
        semilla = request.cookies.get(NOMBRE_COOKIE)
        nueva = semilla is None
        semilla = semilla or protector.nueva_semilla()
        respuesta = _render(
            plantillas,
            request,
            catalogo,
            definicion,
            csrf_token=protector.token(semilla),
            estado="enviado" if enviado else None,
        )
        if nueva:
            respuesta.set_cookie(
                NOMBRE_COOKIE,
                semilla,
                max_age=DURACION_COOKIE_SEGUNDOS,
                httponly=True,
                samesite="strict",
                secure=cookie_secure,
                path="/",
            )
        return respuesta

    async def recibir(request: Request) -> Response:
        try:
            declarado = int(request.headers.get("content-length", "0"))
        except ValueError:
            return Response(status_code=400)
        if declarado > TAMANO_MAXIMO_CUERPO:
            return Response(status_code=413)
        if "content-length" not in request.headers:
            # Sin longitud declarada el cuerpo podría venir chunked y saltarse el tope.
            return Response(status_code=411)
        if not _origen_de_mismo_sitio(request, base_url):
            return Response(status_code=403, headers=CABECERAS_SIN_CACHE)

        formulario = await request.form()
        valores = {k: v for k, v in formulario.multi_items() if isinstance(v, str)}

        # CSRF: sin cookie de semilla o con un token que no corresponde, no se procesa nada.
        semilla = request.cookies.get(NOMBRE_COOKIE)
        if not protector.valido(semilla, valores.get(NOMBRE_CAMPO)):
            return Response(status_code=403, headers=CABECERAS_SIN_CACHE)
        csrf_token = protector.token(semilla or "")

        # Campo trampa: si un bot lo completa, respondemos como si hubiera salido bien.
        if valores.get("url_sitio", "").strip():
            return _render(plantillas, request, catalogo, definicion, csrf_token=csrf_token, estado="enviado")

        entrada = {c.nombre: valores.get(c.nombre, "") for c in definicion.campos}
        try:
            datos = definicion.modelo.model_validate(entrada)
        except ValidationError as error:
            errores = {
                str(e["loc"][0]): MENSAJE_CAMPO for e in error.errors() if e["loc"]
            }
            return _render(
                plantillas,
                request,
                catalogo,
                definicion,
                csrf_token=csrf_token,
                valores=valores,
                errores=errores,
                status=422,
            )

        ip = request.client.host if request.client else "desconocida"
        # El envío SMTP es bloqueante: va a un hilo para no frenar el event loop del sitio.
        resultado = await run_in_threadpool(servicio.enviar, definicion, datos, ip)
        if resultado is Resultado.ENVIADO:
            return Response(
                status_code=303,
                headers={
                    "Location": f"{definicion.ruta}?enviado=1",
                    **CABECERAS_SIN_CACHE,
                },
            )
        if resultado in (Resultado.TOPE_GLOBAL, Resultado.TOPE_CORREO):
            # Tope diario: no se envía nada y no se consume el cupo por IP.
            return _render(
                plantillas,
                request,
                catalogo,
                definicion,
                csrf_token=csrf_token,
                estado=resultado.value,
                valores=valores,
                status=429,
            )
        if resultado is Resultado.LIMITE:
            return _render(
                plantillas,
                request,
                catalogo,
                definicion,
                csrf_token=csrf_token,
                estado="limite",
                valores=valores,
                status=429,
            )
        return _render(
            plantillas,
            request,
            catalogo,
            definicion,
            csrf_token=csrf_token,
            estado="fallo",
            valores=valores,
            status=503,
        )

    # HEAD igual que GET (status y cabeceras): un monitor o `curl -I` no debe ver un 404 falso.
    app.add_api_route(
        definicion.ruta, mostrar, methods=["GET", "HEAD"], include_in_schema=False
    )
    app.add_api_route(
        definicion.ruta, recibir, methods=["POST"], include_in_schema=False
    )


def registrar_formularios(
    app: FastAPI,
    servicio: ServicioFormularios,
    plantillas: Jinja2Templates,
    catalogo: Catalogo,
    habilitados: bool,
    cookie_secure: bool = True,
    base_url: str = "",
) -> None:
    protector = ProtectorCsrf()
    for definicion in DEFINICIONES:
        _registrar(app, definicion, servicio, plantillas, catalogo, habilitados, protector, cookie_secure, base_url)
