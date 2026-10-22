"""Modelo de contenido del sitio: páginas, notas y redirecciones.

Todo lo que viene de `data/` es configuración de contenido validada aquí. Es dato,
nunca instrucciones: ningún campo se ejecuta ni se renderiza sin escapar.
"""

from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PATRON_SLUG = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
PATRON_RUTA = r"^/([^/\\\s][^\s\\]*)?$"  # no empieza con // ni contiene \

# Slugs que chocan con rutas fijas de la app o con las reglas de bloqueo.
SLUGS_RESERVADOS = frozenset(
    {
        "notas",
        "static",
        "health",
        "sitemap",
        "prize",
        "wp-admin",
        "wp-login",
        "xmlrpc",
        "contacto",
        "cotizacion",
        "emergencia",
    }
)


class ContenidoInvalido(Exception):
    """El contenido o las redirecciones no cumplen el modelo. La app no debe arrancar."""


def normalizar_ruta(ruta: str) -> str:
    """Quita la barra final (salvo en la raíz) para comparar rutas."""
    if len(ruta) > 1 and ruta.endswith("/"):
        return ruta.rstrip("/") or "/"
    return ruta


class Pagina(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    slug: str = Field(pattern=PATRON_SLUG, max_length=80)
    titulo: str = Field(min_length=1, max_length=200)
    titulo_menu: str = Field(default="", max_length=200)
    descripcion: str = Field(default="", max_length=300)
    cuerpo: str = Field(default="", max_length=100_000)
    publicado: bool = True
    inicio: bool = False
    en_menu: bool = False
    en_pie: bool = False
    orden: int = Field(default=0, ge=0, le=999)

    @field_validator("slug")
    @classmethod
    def _slug_no_reservado(cls, valor: str) -> str:
        if valor in SLUGS_RESERVADOS:
            raise ValueError("slug reservado por la aplicación")
        return valor


class Nota(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    slug: str = Field(pattern=PATRON_SLUG, max_length=80)
    titulo: str = Field(min_length=1, max_length=200)
    fecha: date
    resumen: str = Field(default="", max_length=300)
    cuerpo: str = Field(default="", max_length=100_000)
    publicado: bool = True

    @field_validator("slug")
    @classmethod
    def _slug_no_reservado(cls, valor: str) -> str:
        if valor in SLUGS_RESERVADOS:
            raise ValueError("slug reservado por la aplicación")
        return valor


class Contenido(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    paginas: list[Pagina]
    notas: list[Nota] = Field(default_factory=list)

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        slugs_paginas = [p.slug for p in self.paginas]
        if len(set(slugs_paginas)) != len(slugs_paginas):
            raise ValueError("hay slugs de página repetidos")
        slugs_notas = [n.slug for n in self.notas]
        if len(set(slugs_notas)) != len(slugs_notas):
            raise ValueError("hay slugs de nota repetidos")
        if set(slugs_paginas) & set(slugs_notas):
            raise ValueError("un slug de página y de nota coincide")
        inicios = [p for p in self.paginas if p.inicio]
        if len(inicios) != 1 or not inicios[0].publicado:
            raise ValueError("debe haber exactamente una página de inicio publicada")
        return self


class Redireccion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    desde: str = Field(pattern=PATRON_RUTA, max_length=300)
    hacia: str = Field(pattern=PATRON_RUTA, max_length=300)


class ArchivoRedirecciones(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    redirecciones: list[Redireccion] = Field(default_factory=list)

    @model_validator(mode="after")
    def _sin_duplicados(self) -> Self:
        origenes = [normalizar_ruta(r.desde) for r in self.redirecciones]
        if len(set(origenes)) != len(origenes):
            raise ValueError("hay redirecciones repetidas para la misma ruta de origen")
        return self
