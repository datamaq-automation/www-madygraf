"""Fábrica de la aplicación. Si el contenido es inválido, falla al arrancar."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.adapters.repositorio_yaml import cargar_contenido, cargar_redirecciones
from src.application.catalogo import Catalogo
from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.cabeceras import CabecerasSeguridad
from src.infrastructure.fastapi.rutas import registrar_rutas


def create_app(settings: Settings | None = None) -> FastAPI:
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

    app.mount(
        "/static",
        StaticFiles(directory=str(settings.directorio_estaticos)),
        name="static",
    )
    registrar_rutas(app, catalogo, plantillas, settings.base_url)
    app.add_middleware(CabecerasSeguridad)
    return app
