"""Adaptador SMTP con smtplib mockeado: nunca se conecta a un servidor real."""

from unittest.mock import patch

import pytest

from src.adapters.correo_smtp import SmtpCorreo
from src.domain.formularios import ErrorEnvioCorreo

HOST = "smtp.example.test"


def _correo(**kwargs):
    base = dict(
        host=HOST,
        puerto=587,
        usuario="usuario-falso",
        clave="clave-falsa",
        remitente="web@example.test",
        destinatario="ventas@example.test",
    )
    base.update(kwargs)
    return SmtpCorreo(**base)


def test_envio_por_starttls_con_login_y_reply_to():
    with patch("src.adapters.correo_smtp.smtplib.SMTP") as smtp_cls:
        smtp = smtp_cls.return_value.__enter__.return_value
        _correo().enviar("[Web Madygraf] Contacto", "Cuerpo", "ana@example.com")

    smtp_cls.assert_called_once_with(HOST, 587, timeout=10.0)
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("usuario-falso", "clave-falsa")
    mensaje = smtp.send_message.call_args.args[0]
    assert mensaje["Subject"] == "[Web Madygraf] Contacto"
    assert mensaje["From"] == "web@example.test"
    assert mensaje["To"] == "ventas@example.test"
    assert mensaje["Reply-To"] == "ana@example.com"


def test_puerto_465_usa_tls_implicito():
    with patch("src.adapters.correo_smtp.smtplib.SMTP_SSL") as ssl_cls:
        smtp = ssl_cls.return_value.__enter__.return_value
        _correo(puerto=465).enviar("Asunto", "Cuerpo", None)
    smtp.send_message.assert_called_once()
    assert ssl_cls.call_args.args[:2] == (HOST, 465)


def test_sin_reply_to_no_agrega_cabecera():
    with patch("src.adapters.correo_smtp.smtplib.SMTP") as smtp_cls:
        smtp = smtp_cls.return_value.__enter__.return_value
        _correo().enviar("Asunto", "Cuerpo", None)
    assert smtp.send_message.call_args.args[0]["Reply-To"] is None


def test_sin_configuracion_no_intenta_conectar():
    with patch("src.adapters.correo_smtp.smtplib.SMTP") as smtp_cls:
        with pytest.raises(ErrorEnvioCorreo, match="no configurado"):
            _correo(host=None).enviar("Asunto", "Cuerpo", None)
    smtp_cls.assert_not_called()


def test_error_de_red_no_filtra_detalle_del_servidor():
    with patch("src.adapters.correo_smtp.smtplib.SMTP", side_effect=OSError("detalle-interno")):
        with pytest.raises(ErrorEnvioCorreo) as error:
            _correo().enviar("Asunto", "Cuerpo", None)
    assert str(error.value) == "fallo al enviar por SMTP"
    assert "detalle-interno" not in str(error.value)
