# SPDX-License-Identifier: AGPL-3.0-or-later
"""Configuración por variables de entorno. Ningún secreto vive en el código."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
PATRON_BASE_URL = re.compile(r"^https?://[^\s/]+$")


def _booleano_estricto(nombre: str, por_defecto: str) -> bool:
    """Acepta solo 'true' o 'false' (como TIENDA_HABILITADA en www-madypack). Otro valor no arranca."""
    valor = os.environ.get(nombre, por_defecto)
    if valor not in ("true", "false"):
        raise ValueError(f"{nombre} debe ser 'true' o 'false', no '{valor}'. La app no arranca.")
    return valor == "true"


def _lista_hosts() -> tuple[str, ...]:
    """ALLOWED_HOSTS: lista separada por comas. Vacía = sin filtro de Host (desactivado)."""
    crudo = os.environ.get("ALLOWED_HOSTS", "")
    hosts = tuple(h.strip().lower() for h in crudo.split(",") if h.strip())
    for host in hosts:
        if any(c in host for c in "/ \t\\") or "://" in host:
            raise ValueError(f"ALLOWED_HOSTS: '{host}' no es un nombre de host válido")
    return hosts


def _entero_no_negativo(nombre: str, por_defecto: int) -> int:
    """Entero >= 0 desde el entorno. 0 suele significar 'sin tope'. Otro valor no arranca la app."""
    crudo = os.environ.get(nombre, str(por_defecto))
    if not crudo.isdigit():
        raise ValueError(f"{nombre} debe ser un entero mayor o igual que 0, no '{crudo}'.")
    return int(crudo)


def _puerto_smtp() -> int:
    crudo = os.environ.get("SMTP_PORT", "587")
    if not crudo.isdigit() or not 1 <= int(crudo) <= 65535:
        raise ValueError("SMTP_PORT debe ser un puerto válido")
    return int(crudo)


@dataclass(frozen=True)
class Settings:
    directorio_contenido: Path
    archivo_redirecciones: Path
    directorio_plantillas: Path
    directorio_estaticos: Path
    base_url: str
    # SMTP: si faltan estas variables, los formularios responden 503 y no envían nada.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = field(default=None, repr=False)
    smtp_from: str | None = None
    smtp_to: str | None = None
    # Formularios apagados por defecto: /contacto/, /cotizacion/ y /emergencia/ responden 503.
    formularios_habilitados: bool = False
    # Topes diarios de envíos (0 = sin tope). Producción: 50 por día y 3 por dirección (desde_entorno).
    formularios_tope_diario: int = 0
    formularios_tope_por_correo: int = 0
    # Hosts permitidos (cabecera Host). Vacío = sin filtro, para no romper nada hasta que se configure.
    allowed_hosts: tuple[str, ...] = ()
    # Cookie CSRF con flag Secure. Por defecto true (producción, HTTPS); en desarrollo sobre HTTP poner COOKIE_SECURE=false.
    cookie_secure: bool = True
    # Commit desplegado (lo escribe el flujo de despliegue). Ver src/infrastructure/config/version.py.
    archivo_version: Path = RAIZ / "VERSION"
    # Contador agregado de formularios (formularios.json). Vacía por defecto: no escribe nada.
    formularios_contador: Path | None = None

    @classmethod
    def desde_entorno(cls) -> "Settings":
        base_url = os.environ.get("SITE_BASE_URL", "").rstrip("/")
        if not base_url:
            raise ValueError(
                "SITE_BASE_URL es obligatoria: el origen público exacto, p. ej. https://madygraf.com"
            )
        if not PATRON_BASE_URL.match(base_url):
            raise ValueError("SITE_BASE_URL debe ser un origen http(s) sin ruta")
        return cls(
            directorio_contenido=Path(
                os.environ.get("CONTENT_DIR", RAIZ / "data" / "content")
            ),
            archivo_redirecciones=Path(
                os.environ.get("REDIRECTS_FILE", RAIZ / "data" / "redirects.yml")
            ),
            directorio_plantillas=RAIZ / "templates",
            directorio_estaticos=RAIZ / "static",
            base_url=base_url,
            smtp_host=os.environ.get("SMTP_HOST") or None,
            smtp_port=_puerto_smtp(),
            smtp_user=os.environ.get("SMTP_USER") or None,
            smtp_password=os.environ.get("SMTP_PASSWORD") or None,
            smtp_from=os.environ.get("SMTP_FROM") or None,
            smtp_to=os.environ.get("SMTP_TO") or None,
            formularios_habilitados=_booleano_estricto("FORMULARIOS_HABILITADOS", "false"),
            allowed_hosts=_lista_hosts(),
            formularios_tope_diario=_entero_no_negativo("FORMULARIOS_TOPE_DIARIO", 50),
            formularios_tope_por_correo=_entero_no_negativo("FORMULARIOS_TOPE_POR_CORREO", 3),
            cookie_secure=_booleano_estricto("COOKIE_SECURE", "true"),
            formularios_contador=_ruta_opcional("FORMULARIOS_CONTADOR"),
        )


def _ruta_opcional(nombre: str) -> Path | None:
    crudo = os.environ.get(nombre, "").strip()
    return Path(crudo) if crudo else None
