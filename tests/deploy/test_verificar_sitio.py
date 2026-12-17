# SPDX-License-Identifier: AGPL-3.0-or-later
"""scripts/verificar-sitio.sh: solo pedidos GET de lectura, sin formularios ni smoke.sh (que hace un POST)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
VERIFICADOR = RAIZ / "scripts" / "verificar-sitio.sh"


def test_verificador_es_de_solo_lectura() -> None:
    texto = VERIFICADOR.read_text(encoding="utf-8")
    assert not re.search(r"-X\s*POST|--data|\s-d\s|-F\s|--form", texto)
    assert "smoke.sh" not in texto.replace("# No usa smoke.sh", "")


def test_verificador_sintaxis_bash_ok() -> None:
    subprocess.run(["bash", "-n", str(VERIFICADOR)], check=True)


def test_verificador_sin_url_sale_con_2() -> None:
    resultado = subprocess.run(["bash", str(VERIFICADOR)], capture_output=True, text=True)
    assert resultado.returncode == 2
    assert "uso:" in resultado.stderr
