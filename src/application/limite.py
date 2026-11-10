"""Límite de envíos por IP, en memoria. Sin base de datos ni disco.

Se cuentan los intentos de envío que pasaron validación (los rechazados por
validación o por el campo trampa no consumen cupo). Al reiniciar el proceso el
contador se pierde; es aceptable para este volumen y no persiste datos.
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
    ) -> None:
        self._maximo = maximo
        self._ventana = ventana_segundos
        self._reloj = reloj
        self._intentos: dict[str, deque[float]] = {}
        self._lock = Lock()

    def permitir(self, ip: str) -> bool:
        """Registra un intento y devuelve True si está dentro del límite."""
        with self._lock:
            ahora = self._reloj()
            self._purgar(ahora)
            intentos = self._intentos.setdefault(ip, deque())
            while intentos and ahora - intentos[0] >= self._ventana:
                intentos.popleft()
            if len(intentos) >= self._maximo:
                return False
            intentos.append(ahora)
            return True

    def _purgar(self, ahora: float) -> None:
        """Quita las IP sin intentos vigentes para acotar la memoria."""
        vencidas = [
            ip
            for ip, intentos in self._intentos.items()
            if not intentos or ahora - intentos[-1] >= self._ventana
        ]
        for ip in vencidas:
            del self._intentos[ip]
