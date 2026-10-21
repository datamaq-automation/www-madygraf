"""Envío por SMTP. Único medio de salida de los formularios.

Requiere TLS: en el puerto 587 se exige STARTTLS (si el servidor no lo ofrece, falla);
en el 465 se usa TLS implícito. Las credenciales vienen de variables de entorno y no se
registran. El error que sube no incluye el detalle del servidor ni los datos del mensaje.
"""

import smtplib
import ssl
from email.message import EmailMessage

from src.domain.formularios import ErrorEnvioCorreo
from src.infrastructure.config.settings import Settings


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
    ) -> None:
        self._host = host
        self._puerto = puerto
        self._usuario = usuario
        self._clave = clave
        self._remitente = remitente
        self._destinatario = destinatario
        self._timeout = timeout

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

        contexto = ssl.create_default_context()
        try:
            if self._puerto == 465:
                with smtplib.SMTP_SSL(
                    self._host, self._puerto, timeout=self._timeout, context=contexto
                ) as smtp:
                    self._autenticar(smtp)
                    smtp.send_message(mensaje)
            else:
                with smtplib.SMTP(
                    self._host, self._puerto, timeout=self._timeout
                ) as smtp:
                    smtp.starttls(context=contexto)
                    self._autenticar(smtp)
                    smtp.send_message(mensaje)
        except (smtplib.SMTPException, OSError):
            raise ErrorEnvioCorreo("fallo al enviar por SMTP") from None

    def _autenticar(self, smtp: smtplib.SMTP) -> None:
        if self._usuario and self._clave:
            smtp.login(self._usuario, self._clave)
