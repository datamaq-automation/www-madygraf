# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gates de licencia: cabeceras SPDX, LICENSE y NOTICE, y compatibilidad de las dependencias Python con AGPL-3.0-or-later."""

from __future__ import annotations

import importlib.metadata as md
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SPDX_ESPERADO = "SPDX-License-Identifier: AGPL-3.0-or-later"

# Licencias compatibles con GNU AGPL-3.0-or-later (permisivas, copyleft débil o AGPL/GPLv3+).
# Cualquier licencia nueva fuera de esta lista (o GPL-2.0-only / propietaria) falla el gate.
LICENCIAS_COMPATIBLES: frozenset[str] = frozenset(
    {
        "AGPL-3.0-or-later",
        "Apache-2.0",
        "Apache-2.0 OR BSD-2-Clause",
        "BlueOak-1.0.0",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "CC0-1.0",
        "GPL-3.0-or-later",
        "ISC",
        "LGPL-2.1-or-later",
        "LGPL-3.0-or-later",
        "MIT",
        "MIT License",
        "MPL-2.0",
        "PSF-2.0",
        "Unlicense",
    }
)

MAPA_CLASSIFIERS: dict[str, str] = {
    "License :: OSI Approved :: Apache Software License": "Apache-2.0",
    "License :: OSI Approved :: BSD License": "BSD-3-Clause",
    "License :: OSI Approved :: ISC License (ISCL)": "ISC",
    "License :: OSI Approved :: MIT License": "MIT",
    "License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "License :: OSI Approved :: Python Software Foundation License": "PSF-2.0",
}


def _licencia_distribucion(dist: md.Distribution) -> str:
    """Extrae la licencia normalizada desde los metadatos de un paquete Python."""
    expr = dist.metadata.get("License-Expression")
    if expr:
        return expr.strip()

    lic = dist.metadata.get("License")
    if lic and lic.strip() and lic.strip().upper() != "UNKNOWN":
        primera = lic.strip().splitlines()[0].strip()
        if primera in LICENCIAS_COMPATIBLES:
            return primera

    for classifier in dist.metadata.get_all("Classifier") or []:
        if classifier in MAPA_CLASSIFIERS:
            return MAPA_CLASSIFIERS[classifier]

    return (lic or "UNKNOWN").strip().splitlines()[0].strip()


def test_archivos_license_y_notice() -> None:
    """LICENSE es el texto AGPL completo; NOTICE declara la licencia y el contenido excluido."""
    licencia = RAIZ / "LICENSE"
    assert licencia.is_file(), "Falta el archivo LICENSE en la raíz del repositorio"
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in licencia.read_text(encoding="utf-8")

    aviso = (RAIZ / "NOTICE").read_text(encoding="utf-8")
    assert "AGPL-3.0-or-later" in aviso
    assert "MARCAS Y CONTENIDOS FUERA DE LA LICENCIA" in aviso
    assert (RAIZ / "licencias" / "LEEME.md").is_file()


def test_archivos_de_codigo_tienen_cabecera_spdx() -> None:
    """Todo el código propio (src, tests, scripts, deploy, static/js y static/css) lleva SPDX."""
    directorios = [
        RAIZ / "src",
        RAIZ / "tests",
        RAIZ / "scripts",
        RAIZ / "deploy",
        RAIZ / "static" / "js",
        RAIZ / "static" / "css",
    ]
    extensiones = {".py", ".sh", ".js", ".css"}
    candidatos: list[Path] = []
    for directorio in directorios:
        for ruta in directorio.rglob("*"):
            if "__pycache__" in ruta.parts or "venv" in ruta.parts:
                continue
            if ruta.is_file() and ruta.suffix in extensiones:
                candidatos.append(ruta)

    faltantes = [
        str(ruta.relative_to(RAIZ))
        for ruta in sorted(set(candidatos))
        if not (ruta.name == "__init__.py" and ruta.stat().st_size == 0)
        and SPDX_ESPERADO not in ruta.read_text(encoding="utf-8")
    ]
    assert not faltantes, f"Archivos sin cabecera '{SPDX_ESPERADO}':\n" + "\n".join(faltantes)


def test_dependencias_python_compatibles_con_agpl() -> None:
    """Falla si algún paquete Python instalado tiene licencia incompatible o desconocida."""
    incompatibles: list[str] = []
    for dist in sorted(md.distributions(), key=lambda d: d.metadata["Name"].lower()):
        nombre = dist.metadata["Name"]
        licencia = _licencia_distribucion(dist)
        if licencia not in LICENCIAS_COMPATIBLES:
            incompatibles.append(f"{nombre}=={dist.version}: {licencia}")

    assert not incompatibles, (
        "Dependencias Python con licencia no verificada/incompatible con AGPL-3.0-or-later:\n"
        + "\n".join(incompatibles)
    )
