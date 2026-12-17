# SPDX-License-Identifier: AGPL-3.0-or-later
"""La unidad por defecto debe ser portable a systemd 239 (EL8, el servidor).

Las directivas que solo existen desde systemd 244 no pueden estar activas: systemd 239 las
ignora ("Unknown lvalue") y el endurecimiento que prometen no se aplica. Pueden quedar
comentadas, en el bloque marcado como "Solo systemd >= 244".
"""

import pytest

from src.infrastructure.config.settings import RAIZ

UNIDAD = RAIZ / "deploy" / "madygraf-web.service"

# Directivas que DevOps comprobó como desconocidas en systemd 239 (systemd-analyze verify).
DESDE_244 = (
    "ProtectKernelLogs",
    "ProtectClock",
    "ProtectHostname",
    "ProtectProc",
    "ProcSubset",
)


def _lineas_activas(texto: str) -> list[str]:
    return [
        l.strip()
        for l in texto.splitlines()
        if l.strip() and not l.lstrip().startswith("#")
    ]


def test_la_unidad_no_activa_directivas_de_systemd_244_o_posterior():
    activas = _lineas_activas(UNIDAD.read_text(encoding="utf-8"))
    claves = {l.split("=", 1)[0] for l in activas if "=" in l}
    for directiva in DESDE_244:
        assert directiva not in claves, (
            f"{directiva} requiere systemd >= 244; el servidor tiene 239"
        )


def test_las_directivas_de_244_quedan_en_el_bloque_comentado_marcado():
    texto = UNIDAD.read_text(encoding="utf-8")
    assert "Solo systemd >= 244" in texto
    assert "NO ACTIVO" in texto
    for directiva in DESDE_244:
        assert f"#{directiva}=" in texto, directiva


@pytest.mark.parametrize("directiva", DESDE_244)
def test_cada_directiva_de_244_aparece_una_sola_vez(directiva: str):
    texto = UNIDAD.read_text(encoding="utf-8")
    assert texto.count(f"{directiva}=") == 1
