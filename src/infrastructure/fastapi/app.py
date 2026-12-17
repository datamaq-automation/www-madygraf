# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fábrica de la aplicación. Si el contenido es inválido, falla al arrancar."""

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import Scope

import threading

from src.adapters.contador_archivo import escribir_atomico, leer
from src.adapters.correo_smtp import SmtpCorreo
from src.adapters.markdown import atributos_dimensiones
from src.adapters.repositorio_yaml import cargar_contenido, cargar_redirecciones
from src.application.catalogo import Catalogo
from src.application.contador_formularios import ContadorFormularios
from src.application.formularios import ServicioFormularios
from src.application.limite import LimitadorPorIP
from src.application.topes import TopesDiarios
from src.domain.aviso import AVISO_RECONSTRUCCION
from src.domain.formularios import PuertoCorreo
from src.infrastructure.config.settings import Settings
from src.infrastructure.config.version import leer_commit, version_estaticos
from src.infrastructure.fastapi.cabeceras import CabecerasSeguridad
from src.infrastructure.fastapi.formularios import registrar_formularios
from src.infrastructure.fastapi.rutas import es_adjunto_permitido, registrar_rutas


class EstaticosSeguros(StaticFiles):
    """Sirve `static/` tal cual, salvo los adjuntos de WordPress con extensión fuera de la lista permitida."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        if path.lower().startswith("wp-content/uploads/") and not es_adjunto_permitido(
            path
        ):
            return PlainTextResponse("Not Found", status_code=404)
        return await super().get_response(path, scope)


def create_app(
    settings: Settings | None = None,
    correo: PuertoCorreo | None = None,
    limitador: LimitadorPorIP | None = None,
) -> FastAPI:
    settings = settings or Settings.desde_entorno()

    # Validación al arrancar: si algo no cumple el modelo, la excepción corta el arranque.
    contenido = cargar_contenido(settings.directorio_contenido)
    redirecciones = cargar_redirecciones(settings.archivo_redirecciones)
    catalogo = Catalogo(contenido, redirecciones)

    app = FastAPI(
        title="Madygraf",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    plantillas = Jinja2Templates(directory=str(settings.directorio_plantillas))
    # El catálogo no cambia después del arranque: menú y pie son globales de las plantillas.
    plantillas.env.globals["menu"] = catalogo.paginas_en_menu()
    plantillas.env.globals["pie"] = catalogo.paginas_en_pie()
    plantillas.env.globals["aviso"] = AVISO_RECONSTRUCCION
    plantillas.env.globals["dimensiones_img"] = lambda src: Markup(atributos_dimensiones(src))
    commit = leer_commit(settings.archivo_version)
    plantillas.env.globals["static_v"] = version_estaticos(commit)

    app.mount(
        "/static",
        EstaticosSeguros(directory=str(settings.directorio_estaticos)),
        name="static",
    )
    contador = _contador_si_configurado(settings)
    servicio = ServicioFormularios(
        correo or SmtpCorreo.desde_settings(settings),
        limitador or LimitadorPorIP(),
        TopesDiarios(
            settings.formularios_tope_diario, settings.formularios_tope_por_correo
        ),
        contador=contador,
    )
    # Antes que las rutas de contenido: el catch-all no debe capturar los formularios.
    registrar_formularios(
        app,
        servicio,
        plantillas,
        catalogo,
        settings.formularios_habilitados,
        cookie_secure=settings.cookie_secure,
        base_url=settings.base_url,
    )
    registrar_rutas(
        app,
        catalogo,
        plantillas,
        settings.base_url,
        commit,
        settings.directorio_estaticos / "wp-content" / "uploads",
    )
    app.add_middleware(CabecerasSeguridad)
    if settings.allowed_hosts:
        # Cabecera Host fuera de la lista: 400 antes de llegar a las rutas.
        app.add_middleware(
            TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts)
        )
    return app


INTERVALO_CONTADOR_SEGUNDOS = 60


def _contador_si_configurado(settings: Settings) -> ContadorFormularios | None:
    """Sin FORMULARIOS_CONTADOR no se escribe nada. Con ruta: carga lo existente, escribe al arrancar
    y reescribe cada minuto en segundo plano, así el día de ayer siempre está en el archivo."""
    ruta = settings.formularios_contador
    if ruta is None:
        return None
    contador = ContadorFormularios(escritor=lambda datos: escribir_atomico(ruta, datos))
    contador.cargar(leer(ruta))
    contador.sincronizar()

    def vigilar() -> None:
        while True:
            threading.Event().wait(INTERVALO_CONTADOR_SEGUNDOS)
            contador.sincronizar()

    threading.Thread(target=vigilar, name="contador-formularios", daemon=True).start()
    return contador
