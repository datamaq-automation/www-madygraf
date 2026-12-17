# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cabeceras de seguridad para toda respuesta de la app."""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

CABECERAS_SEGURIDAD = [
    (
        b"content-security-policy",
        b"default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        b"object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    ),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-opener-policy", b"same-origin"),
    # same-site (no same-origin): deja que subdominios de madygraf.com incrusten imágenes y PDF del sitio.
    (b"cross-origin-resource-policy", b"same-site"),
    (b"x-permitted-cross-domain-policies", b"none"),
    (
        b"permissions-policy",
        b"camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), "
        b"accelerometer=(), gyroscope=(), magnetometer=(), browsing-topics=(), interest-cohort=()",
    ),
]


CACHE_INMUTABLE = b"public, max-age=31536000, immutable"


def _es_estatico_versionado(scope: Scope) -> bool:
    """CSS y JS pedidos con `?v=<hash del release>` (ver version_estaticos): su URL cambia con cada release."""
    if not scope.get("path", "").startswith("/static/"):
        return False
    return any(p.startswith(b"v=") for p in scope.get("query_string", b"").split(b"&"))


class CabecerasSeguridad:
    """Middleware ASGI puro: agrega las cabeceras a cada respuesta HTTP."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                cabeceras = list(mensaje.get("headers", []))
                existentes = {nombre for nombre, _ in cabeceras}
                if (
                    mensaje["status"] == 200
                    and b"cache-control" not in existentes
                    and _es_estatico_versionado(scope)
                ):
                    cabeceras.append((b"cache-control", CACHE_INMUTABLE))
                for nombre, valor in CABECERAS_SEGURIDAD:
                    if nombre not in existentes:
                        cabeceras.append((nombre, valor))
                mensaje["headers"] = cabeceras
            await send(mensaje)

        await self._app(scope, receive, enviar)
