"""Configuración por variables de entorno. Ningún secreto vive en el código."""

import os
import re
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
PATRON_BASE_URL = re.compile(r"^https?://[^\s/]+$")


@dataclass(frozen=True)
class Settings:
    directorio_contenido: Path
    archivo_redirecciones: Path
    directorio_plantillas: Path
    directorio_estaticos: Path
    base_url: str

    @classmethod
    def desde_entorno(cls) -> "Settings":
        base_url = os.environ.get("SITE_BASE_URL", "https://madygraf.com").rstrip("/")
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
        )
