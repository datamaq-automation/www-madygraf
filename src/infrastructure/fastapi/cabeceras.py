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
    (b"x-permitted-cross-domain-policies", b"none"),
    (
        b"permissions-policy",
        b"camera=(), microphone=(), geolocation=(), interest-cohort=()",
    ),
]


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
                for nombre, valor in CABECERAS_SEGURIDAD:
                    if nombre not in existentes:
                        cabeceras.append((nombre, valor))
                mensaje["headers"] = cabeceras
            await send(mensaje)

        await self._app(scope, receive, enviar)
