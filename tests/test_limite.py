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
