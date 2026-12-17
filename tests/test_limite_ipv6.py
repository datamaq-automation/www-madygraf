# SPDX-License-Identifier: AGPL-3.0-or-later
"""Límite de envíos: IPv6 agrupada por /64. Un cliente no evade el cupo rotando la parte baja."""

import pytest

from src.application.formularios import Resultado, ServicioFormularios
from src.application.limite import LimitadorPorIP, clave_por_red
from src.domain.formularios import DEFINICIONES, FormularioContacto
from tests.conftest import CorreoFalso

CONTACTO = next(d for d in DEFINICIONES if d.clave == "contacto")


def _datos() -> FormularioContacto:
    return FormularioContacto(
        nombre="Ana Pérez", email="ana@example.com", mensaje="Hola"
    )


def test_ipv6_de_la_misma_red_64_tiene_la_misma_clave():
    assert clave_por_red("2001:db8:1:2::1") == clave_por_red(
        "2001:db8:1:2:ffff:ffff:ffff:ffff"
    )


def test_ipv6_de_redes_64_distintas_tienen_claves_distintas():
    assert clave_por_red("2001:db8:1:2::1") != clave_por_red("2001:db8:1:3::1")


def test_ipv4_no_cambia():
    assert clave_por_red("203.0.113.7") == "203.0.113.7"


def test_ipv4_mapeada_se_trata_como_ipv4():
    assert clave_por_red("::ffff:203.0.113.7") == "203.0.113.7"


def test_texto_no_ip_se_devuelve_tal_cual():
    assert clave_por_red("desconocida") == "desconocida"


@pytest.mark.parametrize("ip", ["203.0.113.7", "2001:db8:1:2::9"])
def test_normalizacion_es_estable(ip):
    assert clave_por_red(clave_por_red(ip)) == clave_por_red(ip)


def test_servicio_cuenta_la_red_completa_no_cada_direccion():
    correo = CorreoFalso()
    servicio = ServicioFormularios(correo, LimitadorPorIP(maximo=2))
    resultados = [
        servicio.enviar(CONTACTO, _datos(), ip)
        for ip in ["2001:db8:1:2::1", "2001:db8:1:2::2", "2001:db8:1:2::3"]
    ]
    assert resultados == [Resultado.ENVIADO, Resultado.ENVIADO, Resultado.LIMITE]
    assert len(correo.enviados) == 2


def test_servicio_no_mezcla_redes_distintas():
    correo = CorreoFalso()
    servicio = ServicioFormularios(correo, LimitadorPorIP(maximo=1))
    assert servicio.enviar(CONTACTO, _datos(), "2001:db8:1:2::1") is Resultado.ENVIADO
    assert servicio.enviar(CONTACTO, _datos(), "2001:db8:1:3::1") is Resultado.ENVIADO
