# SPDX-License-Identifier: AGPL-3.0-or-later
"""La unidad y la documentación deben llevar los límites de recursos y de uvicorn propuestos."""

from src.infrastructure.config.settings import RAIZ

UNIDAD = RAIZ / "deploy" / "madygraf-web.service"
DOCS = RAIZ / "docs" / "DEPLOY.md"

DIRECTIVAS = (
    "MemoryMax=256M",
    "TasksMax=96",
    "LimitNOFILE=1024",
)

FLAGS_UVICORN = (
    "--limit-concurrency 200",
    "--timeout-keep-alive 5",
    "--timeout-graceful-shutdown 15",
)


def _lineas_activas(texto: str) -> list[str]:
    return [
        l.strip()
        for l in texto.splitlines()
        if l.strip() and not l.lstrip().startswith("#")
    ]


def test_la_unidad_activa_los_limites_de_recursos():
    activas = _lineas_activas(UNIDAD.read_text(encoding="utf-8"))
    for directiva in DIRECTIVAS:
        assert directiva in activas, f"falta {directiva} en la unidad (no comentada)"


def test_la_unidad_arranca_uvicorn_con_los_limites():
    activas = _lineas_activas(UNIDAD.read_text(encoding="utf-8"))
    exec_start = next(l for l in activas if l.startswith("ExecStart="))
    for flag in FLAGS_UVICORN:
        assert flag in exec_start, f"falta '{flag}' en ExecStart"


def test_la_documentacion_refleja_los_mismos_limites():
    texto = DOCS.read_text(encoding="utf-8")
    for valor in (*DIRECTIVAS, *FLAGS_UVICORN):
        assert valor in texto, f"docs/DEPLOY.md no menciona {valor}"
