# SPDX-License-Identifier: AGPL-3.0-or-later
"""Límite de envíos por IP, en memoria. Sin base de datos ni disco.

Se cuentan los intentos de envío que pasaron validación (los rechazados por
validación o por el campo trampa no consumen cupo). Al reiniciar el proceso el
contador se pierde; es aceptable para este volumen y no persiste datos.
La memoria está acotada: purga periódica de las IP vencidas y un máximo de entradas.
"""

import ipaddress
import time
from collections import deque
from collections.abc import Callable
from threading import Lock


def clave_por_red(ip: str) -> str:
    """Clave del límite. IPv4 tal cual; IPv6 agrupada por /64, porque un cliente puede rotar la parte baja.

    Una IP que no se puede parsear se usa tal cual, para no perder el conteo.
    """
    try:
        direccion = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if direccion.version == 6 and direccion.ipv4_mapped is not None:
        return str(direccion.ipv4_mapped)
    if direccion.version == 6:
        return str(ipaddress.ip_network(f"{direccion}/64", strict=False))
    return str(direccion)


class LimitadorPorIP:
    def __init__(
        self,
        maximo: int = 5,
        ventana_segundos: float = 3600.0,
        reloj: Callable[[], float] = time.monotonic,
        max_entradas: int = 10_000,
    ) -> None:
        self._maximo = maximo
        self._ventana = ventana_segundos
        self._reloj = reloj
        self._max_entradas = max_entradas
        # La purga completa cuesta O(n): se hace como mucho una vez cada décima de ventana.
        self._intervalo_purga = ventana_segundos / 10
        self._ultima_purga = float("-inf")
        self._intentos: dict[str, deque[float]] = {}
        self._lock = Lock()

    def permitir(self, ip: str) -> bool:
        """Registra un intento y devuelve True si está dentro del límite."""
        with self._lock:
            ahora = self._reloj()
            if ahora - self._ultima_purga >= self._intervalo_purga:
                self._purgar(ahora)
                self._ultima_purga = ahora
            if ip not in self._intentos and len(self._intentos) >= self._max_entradas:
                self._descartar_mas_antigua()
            intentos = self._intentos.setdefault(ip, deque())
            while intentos and ahora - intentos[0] >= self._ventana:
                intentos.popleft()
            if len(intentos) >= self._maximo:
                return False
            intentos.append(ahora)
            return True

    def _descartar_mas_antigua(self) -> None:
        """Tope duro de memoria: ante un barrido de IP se descarta la entrada más antigua (su cupo vuelve a cero)."""
        del self._intentos[next(iter(self._intentos))]

    def _purgar(self, ahora: float) -> None:
        """Quita las IP sin intentos vigentes para acotar la memoria."""
        vencidas = [
            ip
            for ip, intentos in self._intentos.items()
            if not intentos or ahora - intentos[-1] >= self._ventana
        ]
        for ip in vencidas:
            del self._intentos[ip]
