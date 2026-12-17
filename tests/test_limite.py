# SPDX-License-Identifier: AGPL-3.0-or-later
"""Límite de envíos por IP con reloj inyectado."""

from src.application.limite import LimitadorPorIP


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1000.0

    def __call__(self) -> float:
        return self.ahora


def test_permite_hasta_el_maximo_y_bloquea_el_siguiente():
    limitador = LimitadorPorIP(maximo=5, ventana_segundos=3600, reloj=Reloj())
    assert all(limitador.permitir("198.51.100.1") for _ in range(5))
    assert limitador.permitir("198.51.100.1") is False


def test_el_cupo_se_recupera_al_vencer_la_ventana():
    reloj = Reloj()
    limitador = LimitadorPorIP(maximo=2, ventana_segundos=3600, reloj=reloj)
    assert limitador.permitir("198.51.100.1")
    reloj.ahora += 1800
    assert limitador.permitir("198.51.100.1")
    assert not limitador.permitir("198.51.100.1")
    reloj.ahora += 1801  # vence el primer intento
    assert limitador.permitir("198.51.100.1")
    assert not limitador.permitir("198.51.100.1")


def test_cada_ip_tiene_su_propio_cupo():
    limitador = LimitadorPorIP(maximo=1, reloj=Reloj())
    assert limitador.permitir("198.51.100.1")
    assert limitador.permitir("198.51.100.2")
    assert not limitador.permitir("198.51.100.1")


def test_intentos_rechazados_no_consumen_cupo_extra():
    limitador = LimitadorPorIP(maximo=1, ventana_segundos=3600, reloj=Reloj())
    limitador.permitir("198.51.100.1")
    for _ in range(10):
        assert limitador.permitir("198.51.100.1") is False
    assert len(limitador._intentos["198.51.100.1"]) == 1


def test_ips_sin_intentos_vigentes_se_liberan_de_la_memoria():
    reloj = Reloj()
    limitador = LimitadorPorIP(maximo=5, ventana_segundos=60, reloj=reloj)
    limitador.permitir("198.51.100.1")
    limitador.permitir("198.51.100.2")
    reloj.ahora += 61
    limitador.permitir("198.51.100.3")
    assert set(limitador._intentos) == {"198.51.100.3"}


def test_la_purga_completa_no_corre_en_cada_peticion():
    reloj = Reloj()
    limitador = LimitadorPorIP(maximo=5, ventana_segundos=3600, reloj=reloj)
    llamadas = []
    original = limitador._purgar
    limitador._purgar = lambda ahora: (llamadas.append(ahora), original(ahora))[1]
    for i in range(100):
        limitador.permitir(f"198.51.100.{i}")
    assert len(llamadas) == 1  # el reloj no avanzó: solo la primera vez
    reloj.ahora += 361  # pasa una décima de ventana
    limitador.permitir("198.51.100.200")
    assert len(llamadas) == 2


def test_la_memoria_tiene_un_tope_de_entradas():
    limitador = LimitadorPorIP(maximo=5, ventana_segundos=3600, reloj=Reloj(), max_entradas=50)
    for i in range(500):
        assert limitador.permitir(f"2001:db8:{i:x}::/64") is True
    assert len(limitador._intentos) <= 50
    # Las más recientes siguen contadas.
    assert "2001:db8:1f3::/64" in limitador._intentos
