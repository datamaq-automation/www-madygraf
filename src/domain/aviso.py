# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aviso de reconstrucción que el visitante ve antes de entrar al sitio.

El texto vive acá, no en la plantilla: para cambiarlo se edita solo este archivo.
No incluye datos de contacto ni enlaces; el aviso explica, el resto del sitio informa.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AvisoReconstruccion:
    titulo: str
    texto: str
    boton: str


AVISO_RECONSTRUCCION = AvisoReconstruccion(
    titulo="Sitio en reconstrucción",
    texto=(
        "Estamos reconstruyendo el sitio de Madygraf. Algunas secciones están en revisión "
        "y pueden verse incompletas. Gracias por tu paciencia."
    ),
    boton="Entendido",
)
