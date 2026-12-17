# SPDX-License-Identifier: AGPL-3.0-or-later
"""Envío por SMTP. Único medio de salida de los formularios.

Requiere TLS: en el puerto 587 se exige STARTTLS (si el servidor no lo ofrece, falla);
en el 465 se usa TLS implícito. Las credenciales vienen de variables de entorno y no se
registran. El error que sube no incluye el detalle del servidor ni los datos del mensaje.

Reintento: un solo reintento, y solo si el intento falló ANTES de entregarle el mensaje al servidor
(conexión, STARTTLS o login). Si el fallo ocurre durante `send_message` no se reintenta: el servidor
pudo haber aceptado el correo y reenviarlo lo duplicaría. Todo el envío, con el reintento, cabe en
`presupuesto` segundos para no colgar la petición del visitante.
"""

import smtplib
import ssl
import time
from collections.abc import Callable
from email.message import EmailMessage

from src.domain.formularios import ErrorEnvioCorreo
from src.infrastructure.config.settings import Settings


class _FalloAntesDeEnviar(Exception):
    """El mensaje no llegó a entregarse al servidor: reintentar no duplica nada."""


class _FalloEnviando(Exception):
    """El fallo ocurrió al entregar el mensaje: el servidor pudo haberlo aceptado."""


class SmtpCorreo:
    def __init__(
        self,
        host: str | None,
        puerto: int,
        usuario: str | None,
        clave: str | None,
        remitente: str | None,
        destinatario: str | None,
        timeout: float = 10.0,
        presupuesto: float = 15.0,
        pausa: float = 0.5,
        reloj: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self._host = host
        self._puerto = puerto
        self._usuario = usuario
        self._clave = clave
        self._remitente = remitente
        self._destinatario = destinatario
        self._timeout = timeout
        self._presupuesto = presupuesto
        self._pausa = pausa
        self._reloj = reloj
        self._dormir = dormir

    @classmethod
    def desde_settings(cls, settings: Settings) -> "SmtpCorreo":
        return cls(
            host=settings.smtp_host,
            puerto=settings.smtp_port,
            usuario=settings.smtp_user,
            clave=settings.smtp_password,
            remitente=settings.smtp_from,
            destinatario=settings.smtp_to,
        )

    def enviar(self, asunto: str, cuerpo: str, responder_a: str | None) -> None:
        if not (self._host and self._remitente and self._destinatario):
            raise ErrorEnvioCorreo("SMTP no configurado")

        mensaje = EmailMessage()
        mensaje["Subject"] = asunto
        mensaje["From"] = self._remitente
        mensaje["To"] = self._destinatario
        if responder_a:
            mensaje["Reply-To"] = responder_a
        mensaje.set_content(cuerpo)

        inicio = self._reloj()
        try:
            self._intentar(mensaje, self._timeout)
        except _FalloAntesDeEnviar:
            # Reintento único. Solo si queda presupuesto para pausa + un intento útil.
            restante = self._presupuesto - (self._reloj() - inicio) - self._pausa
            if restante < 1.0:
                raise ErrorEnvioCorreo("fallo al enviar por SMTP") from None
            self._dormir(self._pausa)
            try:
                self._intentar(mensaje, min(self._timeout, restante))
            except (_FalloAntesDeEnviar, _FalloEnviando):
                raise ErrorEnvioCorreo("fallo al enviar por SMTP") from None
        except _FalloEnviando:
            raise ErrorEnvioCorreo("fallo al enviar por SMTP") from None

    def _intentar(self, mensaje: EmailMessage, timeout: float) -> None:
        """Un intento. Distingue si el fallo fue antes de entregar el mensaje (reintentable) o durante."""
        contexto = ssl.create_default_context()
        entregando = False
        try:
            if self._puerto == 465:
                with smtplib.SMTP_SSL(
                    self._host, self._puerto, timeout=timeout, context=contexto
                ) as smtp:
                    self._autenticar(smtp)
                    entregando = True
                    smtp.send_message(mensaje)
            else:
                with smtplib.SMTP(self._host, self._puerto, timeout=timeout) as smtp:
                    smtp.starttls(context=contexto)
                    self._autenticar(smtp)
                    entregando = True
                    smtp.send_message(mensaje)
        except (smtplib.SMTPException, OSError):
            raise (_FalloEnviando() if entregando else _FalloAntesDeEnviar()) from None

    def _autenticar(self, smtp: smtplib.SMTP) -> None:
        if self._usuario and self._clave:
            smtp.login(self._usuario, self._clave)
