# SPDX-License-Identifier: AGPL-3.0-or-later
"""Protección CSRF de los formularios: semilla en cookie y token firmado.

La semilla va en una cookie HttpOnly y SameSite=Strict. El token del formulario es
HMAC-SHA256(clave, semilla). La clave vive solo en memoria y se genera al arrancar:
nada se guarda en disco ni en base. Reiniciar la app invalida los formularios abiertos.
"""

import hashlib
import hmac
import secrets

NOMBRE_COOKIE = "madygraf_csrf"
NOMBRE_CAMPO = "csrf_token"
DURACION_COOKIE_SEGUNDOS = 8 * 3600


class ProtectorCsrf:
    def __init__(self) -> None:
        self._clave = secrets.token_bytes(32)

    def nueva_semilla(self) -> str:
        return secrets.token_urlsafe(32)

    def token(self, semilla: str) -> str:
        return hmac.new(self._clave, semilla.encode("ascii"), hashlib.sha256).hexdigest()

    def valido(self, semilla: str | None, token: str | None) -> bool:
        if not semilla or not token:
            return False
        return hmac.compare_digest(self.token(semilla), token)
