# SPDX-License-Identifier: AGPL-3.0-or-later
"""Formularios públicos: campos validados, definiciones y puerto de correo.

Sin persistencia: los datos se validan, se envían por correo y no se guardan en disco
ni en base. Ningún campo acepta HTML; los textos de una línea no aceptan saltos.
"""

import re
from dataclasses import dataclass
from typing import Annotated, Protocol

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

CARACTERES_PROHIBIDOS = re.compile(r"[<>\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _sin_html(valor: str) -> str:
    if CARACTERES_PROHIBIDOS.search(valor):
        raise ValueError("caracteres no permitidos")
    return valor


def _una_linea(valor: str) -> str:
    if "\n" in valor or "\r" in valor or "\t" in valor:
        raise ValueError("debe ser una sola línea")
    return valor


NombreTxt = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=100),
    AfterValidator(_una_linea),
    AfterValidator(_sin_html),
]
LineaTxt = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_una_linea),
    AfterValidator(_sin_html),
]
LineaOpcional = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=200),
    AfterValidator(_una_linea),
    AfterValidator(_sin_html),
]
TelefonoTxt = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=30, pattern=r"^\+?[0-9 ()\-]{6,30}$"
    ),
]
TelefonoOpcional = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=30, pattern=r"^$|^\+?[0-9 ()\-]{6,30}$"
    ),
]
MensajeTxt = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(_sin_html),
]
MensajeOpcional = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=2000),
    AfterValidator(_sin_html),
]
DescripcionTxt = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    AfterValidator(_sin_html),
]


class Formulario(BaseModel):
    """Base de todos los formularios. `url_sitio` es el campo trampa (honeypot)."""

    model_config = ConfigDict(extra="forbid")

    url_sitio: str = Field(default="", max_length=200)


class FormularioContacto(Formulario):
    nombre: NombreTxt
    email: EmailStr
    telefono: TelefonoOpcional = ""
    mensaje: MensajeTxt


class FormularioCotizacion(Formulario):
    nombre: NombreTxt
    email: EmailStr
    telefono: TelefonoOpcional = ""
    empresa: LineaOpcional = ""
    producto: LineaTxt
    cantidad: LineaOpcional = ""
    mensaje: MensajeOpcional = ""


class FormularioEmergencia(Formulario):
    nombre: NombreTxt
    telefono: TelefonoTxt
    ubicacion: LineaTxt
    descripcion: DescripcionTxt


@dataclass(frozen=True)
class CampoFormulario:
    nombre: str
    etiqueta: str
    tipo: str = "text"
    obligatorio: bool = False
    maximo: int = 200


@dataclass(frozen=True)
class DefinicionFormulario:
    clave: str
    ruta: str
    titulo: str
    intro: str
    modelo: type[Formulario]
    campos: tuple[CampoFormulario, ...]


DEFINICIONES: tuple[DefinicionFormulario, ...] = (
    DefinicionFormulario(
        clave="contacto",
        ruta="/contacto/",
        titulo="Contacto",
        intro="Escribinos y te respondemos a la brevedad.",
        modelo=FormularioContacto,
        campos=(
            CampoFormulario("nombre", "Nombre", obligatorio=True, maximo=100),
            CampoFormulario(
                "email",
                "Correo electrónico",
                tipo="email",
                obligatorio=True,
                maximo=254,
            ),
            CampoFormulario("telefono", "Teléfono", tipo="tel", maximo=30),
            CampoFormulario(
                "mensaje", "Mensaje", tipo="textarea", obligatorio=True, maximo=2000
            ),
        ),
    ),
    DefinicionFormulario(
        clave="cotizacion",
        ruta="/cotizacion/",
        titulo="Pedido de cotización",
        intro="Contanos qué necesitás y te enviamos una cotización.",
        modelo=FormularioCotizacion,
        campos=(
            CampoFormulario("nombre", "Nombre", obligatorio=True, maximo=100),
            CampoFormulario(
                "email",
                "Correo electrónico",
                tipo="email",
                obligatorio=True,
                maximo=254,
            ),
            CampoFormulario("telefono", "Teléfono", tipo="tel", maximo=30),
            CampoFormulario("empresa", "Empresa", maximo=200),
            CampoFormulario("producto", "Producto", obligatorio=True, maximo=200),
            CampoFormulario("cantidad", "Cantidad", maximo=200),
            CampoFormulario("mensaje", "Detalles", tipo="textarea", maximo=2000),
        ),
    ),
    DefinicionFormulario(
        clave="emergencia",
        ruta="/emergencia/",
        titulo="Emergencia",
        intro="Para urgencias: dejanos tus datos y te llamamos.",
        modelo=FormularioEmergencia,
        campos=(
            CampoFormulario("nombre", "Nombre", obligatorio=True, maximo=100),
            CampoFormulario(
                "telefono", "Teléfono", tipo="tel", obligatorio=True, maximo=30
            ),
            CampoFormulario("ubicacion", "Ubicación", obligatorio=True, maximo=200),
            CampoFormulario(
                "descripcion",
                "Descripción",
                tipo="textarea",
                obligatorio=True,
                maximo=1000,
            ),
        ),
    ),
)


class ErrorEnvioCorreo(Exception):
    """El correo no se pudo enviar. El mensaje no incluye datos personales."""


class PuertoCorreo(Protocol):
    """Puerto de salida: envía un correo de texto plano. Único medio de salida de datos."""

    def enviar(self, asunto: str, cuerpo: str, responder_a: str | None) -> None: ...
