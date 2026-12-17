# SPDX-License-Identifier: AGPL-3.0-or-later
"""Topes diarios de envíos de formularios: total del sitio y por dirección del visitante.

En memoria, sin base de datos ni disco. Se reinicia con el proceso y al cambiar de día
(hora de Argentina, UTC-3 fijo). Un tope de 0 significa sin tope.

Reservar y liberar son atómicos: dos peticiones simultáneas no superan el tope.
Los formularios sin correo (emergencia) cuentan para el tope global, no para el de correo.
"""

import threading
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

ZONA_ARGENTINA = timezone(timedelta(hours=-3))


def hoy_argentina() -> date:
    return datetime.now(ZONA_ARGENTINA).date()


class TopesDiarios:
    def __init__(
        self,
        maximo_global: int = 0,
        maximo_por_correo: int = 0,
        reloj: Callable[[], date] = hoy_argentina,
    ) -> None:
        self._maximo_global = maximo_global
        self._maximo_por_correo = maximo_por_correo
        self._reloj = reloj
        self._dia: date | None = None
        self._total = 0
        self._por_correo: dict[str, int] = {}
        self._lock = threading.Lock()

    def _renovar(self) -> None:
        """Si cambió el día, los contadores vuelven a cero."""
        hoy = self._reloj()
        if hoy != self._dia:
            self._dia = hoy
            self._total = 0
            self._por_correo = {}

    def motivo_bloqueo(self, correo: str) -> str | None:
        """'global', 'correo' o None. No consume nada."""
        with self._lock:
            self._renovar()
            return self._motivo(correo)

    def reservar(self, correo: str) -> str | None:
        """Como motivo_bloqueo, pero si no hay bloqueo, cuenta el envío de forma atómica."""
        with self._lock:
            self._renovar()
            motivo = self._motivo(correo)
            if motivo is None:
                self._total += 1
                if correo:
                    clave = correo.lower()
                    self._por_correo[clave] = self._por_correo.get(clave, 0) + 1
            return motivo

    def liberar(self, correo: str) -> None:
        """Devuelve un cupo reservado cuando el envío falló."""
        with self._lock:
            self._renovar()
            self._total = max(0, self._total - 1)
            if correo:
                clave = correo.lower()
                if clave in self._por_correo:
                    self._por_correo[clave] -= 1
                    if self._por_correo[clave] <= 0:
                        del self._por_correo[clave]

    def _motivo(self, correo: str) -> str | None:
        if self._maximo_global and self._total >= self._maximo_global:
            return "global"
        if (
            correo
            and self._maximo_por_correo
            and self._por_correo.get(correo.lower(), 0) >= self._maximo_por_correo
        ):
            return "correo"
        return None
