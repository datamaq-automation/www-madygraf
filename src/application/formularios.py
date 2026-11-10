"""Caso de uso de envío de formularios: límite por IP y envío por el puerto de correo.

No guarda nada. Los logs registran solo el nombre del formulario y el resultado,
nunca los datos personales ni la IP.
"""

import logging
from enum import StrEnum

from src.application.limite import LimitadorPorIP, clave_por_red
from src.domain.formularios import (
    DefinicionFormulario,
    ErrorEnvioCorreo,
    Formulario,
    PuertoCorreo,
)

logger = logging.getLogger("madygraf.formularios")


class Resultado(StrEnum):
    ENVIADO = "enviado"
    LIMITE = "limite"
    FALLO = "fallo"


def construir_cuerpo(definicion: DefinicionFormulario, datos: Formulario) -> str:
    """Texto plano del correo. Los valores van tal cual, sin interpretarlos."""
    valores = datos.model_dump()
    lineas = [f"Formulario: {definicion.titulo}", ""]
    for campo in definicion.campos:
        valor = valores.get(campo.nombre, "")
        if campo.tipo == "textarea":
            lineas.append(f"{campo.etiqueta}:")
            lineas.append(valor)
            lineas.append("")
        else:
            lineas.append(f"{campo.etiqueta}: {valor}")
    return "\n".join(lineas)


class ServicioFormularios:
    def __init__(self, correo: PuertoCorreo, limitador: LimitadorPorIP) -> None:
        self._correo = correo
        self._limitador = limitador

    def enviar(
        self, definicion: DefinicionFormulario, datos: Formulario, ip: str
    ) -> Resultado:
        if not self._limitador.permitir(clave_por_red(ip)):
            logger.warning("limite_alcanzado formulario=%s", definicion.clave)
            return Resultado.LIMITE

        asunto = f"[Web Madygraf] {definicion.titulo}"
        cuerpo = construir_cuerpo(definicion, datos)
        responder_a = getattr(datos, "email", None)
        try:
            self._correo.enviar(asunto, cuerpo, responder_a)
        except ErrorEnvioCorreo:
            logger.error("envio_fallido formulario=%s", definicion.clave)
            return Resultado.FALLO

        logger.info("envio_correcto formulario=%s", definicion.clave)
        return Resultado.ENVIADO
