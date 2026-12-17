# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comportamiento del aviso de reconstrucción (static/js/aviso.js) con Node y un DOM mínimo.

La prueba corre tests/js/aviso.test.js con `node --test`. Node viene en el runner de CI.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="Node no instalado: no se puede probar el script del aviso")
def test_aviso_aparece_se_acepta_y_recuerda_en_el_navegador():
    resultado = subprocess.run(
        [NODE, "--test", "tests/js/aviso.test.js"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
