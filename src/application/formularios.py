# SPDX-License-Identifier: AGPL-3.0-or-later
"""Caso de uso de envío de formularios: topes diarios, límite por IP y envío por el puerto de correo.

No guarda nada. Los logs registran solo el nombre del formulario y el resultado,
nunca los datos personales ni la IP.
"""

import logging
from enum import StrEnum

from src.application.contador_formularios import ContadorFormularios
from src.application.limite import LimitadorPorIP, clave_por_red
from src.application.topes import TopesDiarios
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
    TOPE_GLOBAL = "tope_global"
    TOPE_CORREO = "tope_correo"


_RESULTADO_POR_MOTIVO = {
    "global": Resultado.TOPE_GLOBAL,
    "correo": Resultado.TOPE_CORREO,
}


_CONTADOR_POR_RESULTADO = {
    Resultado.ENVIADO: "enviado",
    Resultado.FALLO: "fallido",
    Resultado.LIMITE: "limite",
    Resultado.TOPE_GLOBAL: "tope",
    Resultado.TOPE_CORREO: "tope",
}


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
    def __init__(
        self,
        correo: PuertoCorreo,
        limitador: LimitadorPorIP,
        topes: TopesDiarios | None = None,
        contador: ContadorFormularios | None = None,
    ) -> None:
        self._correo = correo
        self._limitador = limitador
        self._contador = contador
        # Sin topes por defecto: el comportamiento cambia solo si se configuran.
        self._topes = topes or TopesDiarios()

    def enviar(
        self, definicion: DefinicionFormulario, datos: Formulario, ip: str
    ) -> Resultado:
        correo_visitante = getattr(datos, "email", None) or ""

        # Los topes se miran antes del límite por IP: si el tope diario ya se alcanzó,
        # la IP del visitante no gasta su cupo.
        motivo = self._topes.motivo_bloqueo(correo_visitante)
        if motivo is not None:
            logger.warning(
                "tope_alcanzado formulario=%s motivo=%s", definicion.clave, motivo
            )
            return self._cerrar(definicion.clave, _RESULTADO_POR_MOTIVO[motivo])

        if not self._limitador.permitir(clave_por_red(ip)):
            logger.warning("limite_alcanzado formulario=%s", definicion.clave)
            return self._cerrar(definicion.clave, Resultado.LIMITE)

        # Reserva atómica: si otra petición llegó primero y completó el tope, no se envía.
        motivo = self._topes.reservar(correo_visitante)
        if motivo is not None:
            logger.warning(
                "tope_alcanzado formulario=%s motivo=%s", definicion.clave, motivo
            )
            return self._cerrar(definicion.clave, _RESULTADO_POR_MOTIVO[motivo])

        asunto = f"[Web Madygraf] {definicion.titulo}"
        cuerpo = construir_cuerpo(definicion, datos)
        try:
            self._correo.enviar(asunto, cuerpo, correo_visitante or None)
        except ErrorEnvioCorreo:
            # El envío no salió: el cupo reservado vuelve a estar disponible.
            self._topes.liberar(correo_visitante)
            logger.error("envio_fallido formulario=%s", definicion.clave)
            return self._cerrar(definicion.clave, Resultado.FALLO)

        logger.info("envio_correcto formulario=%s", definicion.clave)
        return self._cerrar(definicion.clave, Resultado.ENVIADO)

    def _cerrar(self, clave: str, resultado: Resultado) -> Resultado:
        """Cuenta el resultado en el contador, si hay uno. Nunca cambia ni demora la respuesta."""
        if self._contador is not None:
            try:
                self._contador.registrar(clave, _CONTADOR_POR_RESULTADO[resultado])
            except Exception:  # noqa: BLE001 - el contador nunca rompe el formulario
                logger.error("contador_fallo_en_formulario")
        return resultado
