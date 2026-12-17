# SPDX-License-Identifier: AGPL-3.0-or-later
"""Topes diarios de formularios: total del sitio y por dirección del visitante."""

import threading
from datetime import date

import pytest
from fastapi.testclient import TestClient

from src.application.formularios import Resultado, ServicioFormularios
from src.application.limite import LimitadorPorIP, clave_por_red
from src.application.topes import TopesDiarios
from src.domain.formularios import (
    DEFINICIONES,
    ErrorEnvioCorreo,
    FormularioContacto,
    FormularioEmergencia,
)
from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.app import create_app
from tests.conftest import FIXTURES, CorreoFalso, settings_para

CONTACTO = next(d for d in DEFINICIONES if d.clave == "contacto")
EMERGENCIA = next(d for d in DEFINICIONES if d.clave == "emergencia")


class Reloj:
    def __init__(self, dia: date) -> None:
        self.dia = dia

    def __call__(self) -> date:
        return self.dia


def _contacto(email: str = "ana@example.com") -> FormularioContacto:
    return FormularioContacto(nombre="Ana Pérez", email=email, mensaje="Hola")


# --- contador -------------------------------------------------------------------------


def test_tope_global_bloquea_al_llegar_al_maximo():
    topes = TopesDiarios(maximo_global=2, reloj=Reloj(date(2026, 11, 10)))
    assert topes.reservar("a@example.com") is None
    assert topes.reservar("b@example.com") is None
    assert topes.reservar("c@example.com") == "global"
    assert topes.motivo_bloqueo("c@example.com") == "global"


def test_tope_por_correo_no_afecta_a_otras_direcciones():
    topes = TopesDiarios(maximo_por_correo=2, reloj=Reloj(date(2026, 11, 10)))
    assert topes.reservar("ana@example.com") is None
    assert topes.reservar("ANA@example.com") is None  # sin distinguir mayúsculas
    assert topes.reservar("ana@example.com") == "correo"
    assert topes.reservar("otra@example.com") is None


def test_cero_significa_sin_tope():
    topes = TopesDiarios(
        maximo_global=0, maximo_por_correo=0, reloj=Reloj(date(2026, 11, 10))
    )
    for _ in range(100):
        assert topes.reservar("ana@example.com") is None


def test_los_contadores_vuelven_a_cero_al_cambiar_de_dia():
    reloj = Reloj(date(2026, 11, 10))
    topes = TopesDiarios(maximo_global=1, reloj=reloj)
    assert topes.reservar("a@example.com") is None
    assert topes.reservar("a@example.com") == "global"
    reloj.dia = date(2026, 11, 11)
    assert topes.reservar("a@example.com") is None


def test_liberar_devuelve_el_cupo():
    topes = TopesDiarios(
        maximo_global=1, maximo_por_correo=1, reloj=Reloj(date(2026, 11, 10))
    )
    assert topes.reservar("a@example.com") is None
    topes.liberar("a@example.com")
    assert topes.reservar("a@example.com") is None


def test_sin_correo_cuenta_para_el_global_pero_no_para_el_de_correo():
    topes = TopesDiarios(
        maximo_global=5, maximo_por_correo=1, reloj=Reloj(date(2026, 11, 10))
    )
    for _ in range(3):
        assert topes.reservar("") is None
    assert topes.reservar("") is None


def test_reservas_concurrentes_no_superan_el_tope():
    topes = TopesDiarios(maximo_global=5, reloj=Reloj(date(2026, 11, 10)))
    resultados: list[str | None] = []
    lock = threading.Lock()

    def reservar() -> None:
        r = topes.reservar("a@example.com")
        with lock:
            resultados.append(r)

    hilos = [threading.Thread(target=reservar) for _ in range(40)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert resultados.count(None) == 5


# --- servicio -------------------------------------------------------------------------


def test_tope_global_no_envia_y_no_consume_el_cupo_por_ip():
    correo = CorreoFalso()
    limitador = LimitadorPorIP(maximo=1)
    servicio = ServicioFormularios(
        correo,
        limitador,
        TopesDiarios(maximo_global=1, reloj=Reloj(date(2026, 11, 10))),
    )
    assert (
        servicio.enviar(CONTACTO, _contacto("a@example.com"), "203.0.113.1")
        is Resultado.ENVIADO
    )
    assert (
        servicio.enviar(CONTACTO, _contacto("b@example.com"), "203.0.113.2")
        is Resultado.TOPE_GLOBAL
    )
    assert len(correo.enviados) == 1
    # La IP 203.0.113.2 no gastó su cupo: sigue disponible.
    assert limitador.permitir(clave_por_red("203.0.113.2")) is True


def test_tope_por_correo_responde_tope_correo_y_no_envia():
    correo = CorreoFalso()
    servicio = ServicioFormularios(
        correo,
        LimitadorPorIP(),
        TopesDiarios(maximo_por_correo=1, reloj=Reloj(date(2026, 11, 10))),
    )
    assert (
        servicio.enviar(CONTACTO, _contacto("ana@example.com"), "203.0.113.1")
        is Resultado.ENVIADO
    )
    assert (
        servicio.enviar(CONTACTO, _contacto("ana@example.com"), "203.0.113.2")
        is Resultado.TOPE_CORREO
    )
    assert len(correo.enviados) == 1


def test_fallo_de_smtp_no_consume_el_tope():
    class Caido(CorreoFalso):
        def enviar(self, asunto, cuerpo, responder_a):
            raise ErrorEnvioCorreo("simulado")

    topes = TopesDiarios(
        maximo_global=1, maximo_por_correo=1, reloj=Reloj(date(2026, 11, 10))
    )
    caido = ServicioFormularios(Caido(), LimitadorPorIP(), topes)
    assert (
        caido.enviar(CONTACTO, _contacto("a@example.com"), "203.0.113.1") is Resultado.FALLO
    )
    correo = CorreoFalso()
    sano = ServicioFormularios(correo, LimitadorPorIP(), topes)
    assert (
        sano.enviar(CONTACTO, _contacto("a@example.com"), "203.0.113.1") is Resultado.ENVIADO
    )


def test_emergencia_sin_correo_cuenta_solo_para_el_global():
    correo = CorreoFalso()
    topes = TopesDiarios(
        maximo_global=2, maximo_por_correo=1, reloj=Reloj(date(2026, 11, 10))
    )
    servicio = ServicioFormularios(correo, LimitadorPorIP(maximo=10), topes)
    datos = FormularioEmergencia(
        nombre="Ana", telefono="11 5555 1234", ubicacion="Garín", descripcion="Urgente"
    )
    assert servicio.enviar(EMERGENCIA, datos, "203.0.113.1") is Resultado.ENVIADO
    assert servicio.enviar(EMERGENCIA, datos, "203.0.113.1") is Resultado.ENVIADO
    assert servicio.enviar(EMERGENCIA, datos, "203.0.113.1") is Resultado.TOPE_GLOBAL


# --- endpoint y configuración ---------------------------------------------------------


def test_endpoint_responde_429_con_mensaje_claro_sin_enviar():
    correo = CorreoFalso()
    settings = settings_para(
        FIXTURES / "contenido",
        FIXTURES / "redirecciones.yml",
        formularios_habilitados=True,
    )
    settings = Settings(**{**settings.__dict__, "formularios_tope_diario": 1})
    cliente = TestClient(
        create_app(settings, correo=correo, limitador=LimitadorPorIP())
    )

    def post():
        import re

        token = re.search(
            r'name="csrf_token" value="([^"]+)"', cliente.get("/contacto/").text
        )
        assert token is not None
        datos = {
            "nombre": "Ana Pérez",
            "email": "ana@example.com",
            "mensaje": "Hola",
            "csrf_token": token.group(1),
        }
        return cliente.post("/contacto/", data=datos, follow_redirects=False)

    assert post().status_code == 303
    respuesta = post()
    assert respuesta.status_code == 429
    assert "Hoy se alcanzó el límite" in respuesta.text
    assert len(correo.enviados) == 1


def test_configuracion_topes_por_defecto_en_produccion(monkeypatch):
    monkeypatch.delenv("FORMULARIOS_TOPE_DIARIO", raising=False)
    monkeypatch.delenv("FORMULARIOS_TOPE_POR_CORREO", raising=False)
    s = Settings.desde_entorno()
    assert s.formularios_tope_diario == 50
    assert s.formularios_tope_por_correo == 3


@pytest.mark.parametrize("valor", ["-1", "abc", "1.5", ""])
def test_topes_invalidos_no_arrancan(monkeypatch, valor):
    monkeypatch.setenv("FORMULARIOS_TOPE_DIARIO", valor)
    with pytest.raises(ValueError, match="FORMULARIOS_TOPE_DIARIO"):
        Settings.desde_entorno()


def test_tope_cero_desactiva(monkeypatch):
    monkeypatch.setenv("FORMULARIOS_TOPE_DIARIO", "0")
    assert Settings.desde_entorno().formularios_tope_diario == 0
