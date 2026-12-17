# SPDX-License-Identifier: AGPL-3.0-or-later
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


# --- reintento: solo si el fallo fue antes de entregar el mensaje -------------------------------


class _Reloj:
    def __init__(self):
        self.ahora = 0.0
        self.pausas = []

    def __call__(self):
        return self.ahora

    def dormir(self, segundos):
        self.pausas.append(segundos)
        self.ahora += segundos


def _correo_con_reloj(reloj, **kwargs):
    return _correo(reloj=reloj, dormir=reloj.dormir, **kwargs)


def test_falla_la_conexion_y_el_reintento_envia_una_sola_vez():
    reloj = _Reloj()
    with patch("src.adapters.correo_smtp.smtplib.SMTP") as smtp_cls:
        smtp = smtp_cls.return_value.__enter__.return_value
        smtp_cls.side_effect = [OSError("sin red"), smtp_cls.return_value]
        _correo_con_reloj(reloj).enviar("Asunto", "Cuerpo", None)
    assert smtp_cls.call_count == 2
    smtp.send_message.assert_called_once()
    assert reloj.pausas == [0.5]


def test_falla_el_login_y_el_reintento_envia_una_sola_vez():
    import smtplib

    reloj = _Reloj()
    with patch("src.adapters.correo_smtp.smtplib.SMTP") as smtp_cls:
        smtp = smtp_cls.return_value.__enter__.return_value
        smtp.login.side_effect = [smtplib.SMTPServerDisconnected("cortó"), None]
        _correo_con_reloj(reloj).enviar("Asunto", "Cuerpo", None)
    assert smtp.login.call_count == 2
    smtp.send_message.assert_called_once()


def test_fallo_durante_el_envio_no_se_reintenta_para_no_duplicar():
    import smtplib

    reloj = _Reloj()
    with patch("src.adapters.correo_smtp.smtplib.SMTP") as smtp_cls:
        smtp = smtp_cls.return_value.__enter__.return_value
        smtp.send_message.side_effect = smtplib.SMTPServerDisconnected("cortó al entregar")
        with pytest.raises(ErrorEnvioCorreo):
            _correo_con_reloj(reloj).enviar("Asunto", "Cuerpo", None)
    assert smtp.send_message.call_count == 1
    assert smtp_cls.call_count == 1
    assert reloj.pausas == []


def test_dos_fallos_antes_de_enviar_dan_error_sin_mas_intentos():
    reloj = _Reloj()
    with patch("src.adapters.correo_smtp.smtplib.SMTP", side_effect=OSError("detalle-interno")) as smtp_cls:
        with pytest.raises(ErrorEnvioCorreo) as error:
            _correo_con_reloj(reloj).enviar("Asunto", "Cuerpo", None)
    assert smtp_cls.call_count == 2
    assert "detalle-interno" not in str(error.value)


def test_sin_presupuesto_no_reintenta():
    reloj = _Reloj()

    def lento(*args, **kwargs):
        reloj.ahora += 14.8  # el primer intento agotó casi todo el presupuesto de 15 s
        raise OSError("timeout")

    with patch("src.adapters.correo_smtp.smtplib.SMTP", side_effect=lento) as smtp_cls:
        with pytest.raises(ErrorEnvioCorreo):
            _correo_con_reloj(reloj).enviar("Asunto", "Cuerpo", None)
    assert smtp_cls.call_count == 1


def test_el_reintento_usa_solo_el_tiempo_que_queda():
    reloj = _Reloj()
    llamadas = []

    def lento(host, puerto, timeout):
        llamadas.append(timeout)
        reloj.ahora += 9.0
        raise OSError("timeout")

    with patch("src.adapters.correo_smtp.smtplib.SMTP", side_effect=lento):
        with pytest.raises(ErrorEnvioCorreo):
            _correo_con_reloj(reloj).enviar("Asunto", "Cuerpo", None)
    assert llamadas == [10.0, pytest.approx(5.5)]
