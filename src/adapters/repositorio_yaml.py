# SPDX-License-Identifier: AGPL-3.0-or-later
"""Carga el contenido desde YAML y lo valida con el modelo de dominio.

Cualquier error (archivo ilegible, YAML malformado, campo desconocido, valor fuera de
regla) se convierte en `ContenidoInvalido`. El mensaje nombra el archivo y el campo,
pero no repite el valor: el contenido viene del sitio viejo y no se copia a los logs.
"""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from src.domain.contenido import (
    ArchivoRedirecciones,
    Contenido,
    ContenidoInvalido,
    Nota,
    Pagina,
)


def _leer_yaml(archivo: Path) -> dict[str, Any]:
    try:
        texto = archivo.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ContenidoInvalido(
            f"{archivo.name}: no se pudo leer ({type(error).__name__})"
        ) from None
    try:
        datos = yaml.safe_load(texto)
    except yaml.YAMLError:
        raise ContenidoInvalido(f"{archivo.name}: YAML malformado") from None
    if datos is None:
        return {}
    if not isinstance(datos, dict):
        raise ContenidoInvalido(f"{archivo.name}: se esperaba un mapa en la raíz")
    return datos


def _validar(modelo: type[BaseModel], datos: dict[str, Any], archivo: Path) -> Any:
    try:
        return modelo.model_validate(datos)
    except ValidationError as error:
        campos = ", ".join(
            sorted(
                {".".join(str(p) for p in e["loc"]) or "raíz" for e in error.errors()}
            )
        )
        raise ContenidoInvalido(f"{archivo.name}: campos inválidos: {campos}") from None


def _archivos(directorio: Path) -> list[Path]:
    if not directorio.is_dir():
        return []
    return sorted(p for p in directorio.glob("*.yml") if p.is_file())


def cargar_contenido(directorio: Path) -> Contenido:
    """Lee `paginas/*.yml` y `notas/*.yml` desde `directorio`."""
    paginas: list[Pagina] = []
    for archivo in _archivos(directorio / "paginas"):
        paginas.append(_validar(Pagina, _leer_yaml(archivo), archivo))

    notas: list[Nota] = []
    for archivo in _archivos(directorio / "notas"):
        notas.append(_validar(Nota, _leer_yaml(archivo), archivo))

    try:
        return Contenido(paginas=paginas, notas=notas)
    except ValidationError as error:
        motivos = "; ".join(sorted({e["msg"] for e in error.errors()}))
        raise ContenidoInvalido(f"contenido incoherente: {motivos}") from None


def cargar_redirecciones(archivo: Path) -> ArchivoRedirecciones:
    """Lee `redirects.yml`. Si el archivo no existe, no hay redirecciones."""
    if not archivo.is_file():
        return ArchivoRedirecciones()
    datos = _leer_yaml(archivo)
    return _validar(ArchivoRedirecciones, datos, archivo)
