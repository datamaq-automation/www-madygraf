# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contador agregado de envíos de formularios, por día (hora de Argentina).

Contrato con parte-diario: docs/contador-formularios.md (en el repo parte-diario). Solo conteos por clave.
Nunca se guardan correos, teléfonos, nombres, IPs, cookies ni texto libre. Las claves de formulario se validan
con `[a-z0-9][a-z0-9_-]{0,31}`; una clave que no cumple se cuenta como `otro`.

Este módulo no toca el disco: el escritor se inyecta. Un error del escritor o del reloj se registra y se
ignora: el contador nunca debe romper ni demorar un formulario.
"""

from __future__ import annotations

import copy
import logging
import re
import threading
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("madygraf.contador")

VERSION = 1
RETENCION_DIAS = 35
ZONA = timezone(timedelta(hours=-3))  # Argentina no tiene horario de verano.
CLAVE_OTRO = "otro"
PATRON_CLAVE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
RESULTADOS = ("enviado", "fallido", "tope", "limite")

Escritor = Callable[[dict], None]
Reloj = Callable[[], datetime]


def clave_contador(clave: str) -> str:
    """La clave pública si cumple el formato; si no, el identificador fijo `otro`."""
    return clave if PATRON_CLAVE.fullmatch(clave or "") else CLAVE_OTRO


def dia_de(ahora: datetime) -> str:
    return ahora.astimezone(ZONA).date().isoformat()


def _dia_vacio() -> dict:
    return {
        "enviados": 0,
        "fallidos": 0,
        "por_formulario": {},
        "bloqueados": {"tope": 0, "limite": 0},
    }


def _ayer(hoy: str) -> str:
    return (datetime.fromisoformat(hoy) - timedelta(days=1)).date().isoformat()


class ContadorFormularios:
    def __init__(self, escritor: Escritor, reloj: Reloj | None = None) -> None:
        self._escritor = escritor
        self._reloj = reloj or (lambda: datetime.now(timezone.utc))
        self._dias: dict[str, dict] = {}
        self._lock = threading.Lock()
        # Serializa las escrituras: dos sincronizaciones no pueden terminar fuera de orden.
        self._escritura = threading.Lock()
        self._pendiente = True  # al arrancar siempre hay que escribir
        self._ultimo_dia_escrito: str | None = None

    # --- estado -----------------------------------------------------------------

    def cargar(self, datos: dict | None) -> None:
        """Carga lo que ya estaba escrito, para que un reinicio no borre los conteos del día."""
        if not isinstance(datos, dict) or datos.get("version") != VERSION:
            return
        dias = datos.get("dias")
        if not isinstance(dias, dict):
            return
        with self._lock:
            for dia, valor in dias.items():
                if isinstance(valor, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(dia)):
                    self._dias[dia] = copy.deepcopy(valor)

    def registrar(self, clave: str, resultado: str) -> None:
        """Cuenta un evento. Nunca lanza: los errores se registran y se ignoran."""
        try:
            if resultado not in RESULTADOS:
                return
            dia = dia_de(self._reloj())
            clave = clave_contador(clave)
            with self._lock:
                registro = self._dias.setdefault(dia, _dia_vacio())
                formulario = registro["por_formulario"].setdefault(
                    clave, {"enviados": 0, "fallidos": 0}
                )
                if resultado == "enviado":
                    registro["enviados"] += 1
                    formulario["enviados"] += 1
                elif resultado == "fallido":
                    registro["fallidos"] += 1
                    formulario["fallidos"] += 1
                else:
                    registro["bloqueados"]["tope" if resultado == "tope" else "limite"] += 1
                self._pendiente = True
        except Exception:  # noqa: BLE001 - el formulario no puede fallar por el contador
            logger.error("contador_registro_fallido")

    # --- escritura --------------------------------------------------------------

    def instantanea(self, ahora: datetime) -> dict:
        """Lo que se escribe: retención de 35 días y siempre ayer y hoy, aunque estén en cero."""
        hoy = dia_de(ahora)
        ayer = _ayer(hoy)
        limite = (datetime.fromisoformat(hoy) - timedelta(days=RETENCION_DIAS - 1)).date().isoformat()
        with self._lock:
            dias = {d: copy.deepcopy(v) for d, v in self._dias.items() if limite <= d <= hoy}
        for obligatorio in (ayer, hoy):
            dias.setdefault(obligatorio, _dia_vacio())
        return {
            "version": VERSION,
            "generado": ahora.astimezone(ZONA).isoformat(timespec="seconds"),
            "dias": dict(sorted(dias.items())),
        }

    def sincronizar(self) -> bool:
        """Escribe si hay cambios o si cambió el día desde la última escritura. Devuelve True si escribió."""
        with self._escritura:
            return self._sincronizar()

    def _sincronizar(self) -> bool:
        try:
            ahora = self._reloj()
            hoy = dia_de(ahora)
            if not self._pendiente and self._ultimo_dia_escrito == hoy:
                return False
            # Se toma la instantánea antes de escribir: lo que llegue después queda pendiente.
            self._pendiente = False
            instantanea = self.instantanea(ahora)
            try:
                self._escritor(instantanea)
            except Exception:  # noqa: BLE001
                self._pendiente = True
                logger.error("contador_escritura_fallida")
                return False
            self._ultimo_dia_escrito = hoy
            return True
        except Exception:  # noqa: BLE001
            logger.error("contador_sincronizacion_fallida")
            return False
