# SPDX-License-Identifier: AGPL-3.0-or-later
"""Integración del contador con el servicio de formularios y con la configuración."""

from datetime import datetime
from types import SimpleNamespace

from src.application.contador_formularios import ContadorFormularios, ZONA
from src.application.formularios import Resultado, ServicioFormularios
from tests.test_contador_formularios import contador_con


# --- integración con el servicio de formularios ----------------------------------

class _CorreoOk:
    def enviar(self, asunto, cuerpo, responder_a):
        return None


class _CorreoFalla:
    def enviar(self, asunto, cuerpo, responder_a):
        from src.domain.formularios import ErrorEnvioCorreo

        raise ErrorEnvioCorreo("simulado")


class _LimitadorSiempre:
    def __init__(self, permite):
        self._permite = permite

    def permitir(self, ip):
        return self._permite


class _ContadorRoto:
    def registrar(self, clave, resultado):
        raise RuntimeError("contador roto")


DEFINICION = SimpleNamespace(clave="contacto", titulo="Contacto", campos=[])
DATOS = SimpleNamespace(model_dump=lambda: {}, email="")


def _servicio(correo, permite=True, contador=None):
    return ServicioFormularios(correo, _LimitadorSiempre(permite), contador=contador)


def test_servicio_cuenta_envio_correcto_y_fallido():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    assert _servicio(_CorreoOk(), contador=contador).enviar(DEFINICION, DATOS, "1.2.3.4") == Resultado.ENVIADO
    assert _servicio(_CorreoFalla(), contador=contador).enviar(DEFINICION, DATOS, "1.2.3.4") == Resultado.FALLO
    dia = contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]
    assert dia["enviados"] == 1 and dia["fallidos"] == 1


def test_servicio_cuenta_bloqueo_por_limite():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    assert _servicio(_CorreoOk(), permite=False, contador=contador).enviar(DEFINICION, DATOS, "1.2.3.4") == Resultado.LIMITE
    assert contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]["bloqueados"]["limite"] == 1


def test_servicio_cuenta_tope_aparte_de_fallido():
    from src.application.topes import TopesDiarios

    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    servicio = ServicioFormularios(
        _CorreoOk(), _LimitadorSiempre(True), TopesDiarios(maximo_global=1), contador=contador
    )
    assert servicio.enviar(DEFINICION, DATOS, "1.2.3.4") == Resultado.ENVIADO
    assert servicio.enviar(DEFINICION, DATOS, "1.2.3.4") == Resultado.TOPE_GLOBAL
    dia = contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]
    assert dia["enviados"] == 1
    assert dia["fallidos"] == 0
    assert dia["bloqueados"]["tope"] == 1


def test_contador_que_falla_no_cambia_la_respuesta_del_formulario():
    resultado = _servicio(_CorreoOk(), contador=_ContadorRoto()).enviar(DEFINICION, DATOS, "1.2.3.4")
    assert resultado == Resultado.ENVIADO


def test_sin_contador_el_servicio_funciona_igual():
    assert _servicio(_CorreoOk()).enviar(DEFINICION, DATOS, "1.2.3.4") == Resultado.ENVIADO


# --- configuración ---------------------------------------------------------------

def test_contador_vacio_por_defecto_no_escribe(monkeypatch):
    from src.infrastructure.config.settings import Settings

    monkeypatch.setenv("SITE_BASE_URL", "https://madygraf.com")
    monkeypatch.delenv("FORMULARIOS_CONTADOR", raising=False)
    assert Settings.desde_entorno().formularios_contador is None
    monkeypatch.setenv("FORMULARIOS_CONTADOR", "   ")
    assert Settings.desde_entorno().formularios_contador is None


def test_contador_con_ruta_la_toma_de_la_variable(monkeypatch, tmp_path):
    from src.infrastructure.config.settings import Settings

    monkeypatch.setenv("SITE_BASE_URL", "https://madygraf.com")
    monkeypatch.setenv("FORMULARIOS_CONTADOR", str(tmp_path / "formularios.json"))
    assert Settings.desde_entorno().formularios_contador == tmp_path / "formularios.json"
