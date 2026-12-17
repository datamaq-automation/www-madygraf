# SPDX-License-Identifier: AGPL-3.0-or-later
"""Escritura atómica y lectura del archivo del contador (formularios.json)."""

import json
import os
import stat

import pytest

from src.adapters import contador_archivo



def test_escritura_atomica_crea_archivo_con_modo_640_y_sin_temporales(tmp_path):
    ruta = tmp_path / "formularios.json"
    contador_archivo.escribir_atomico(ruta, {"version": 1, "dias": {}})
    assert json.loads(ruta.read_text(encoding="utf-8")) == {"version": 1, "dias": {}}
    assert stat.S_IMODE(os.stat(ruta).st_mode) == 0o640
    assert [p.name for p in tmp_path.iterdir()] == ["formularios.json"]


def test_escritura_fallida_no_deja_temporales(tmp_path):
    with pytest.raises(OSError):
        contador_archivo.escribir_atomico(tmp_path / "no-existe" / "formularios.json", {"version": 1})
    assert list(tmp_path.iterdir()) == []


def test_escritura_reemplaza_el_archivo_anterior(tmp_path):
    ruta = tmp_path / "formularios.json"
    contador_archivo.escribir_atomico(ruta, {"version": 1, "generado": "a", "dias": {}})
    contador_archivo.escribir_atomico(ruta, {"version": 1, "generado": "b", "dias": {}})
    assert json.loads(ruta.read_text(encoding="utf-8"))["generado"] == "b"


def test_leer_devuelve_none_si_falta_o_no_es_json(tmp_path):
    assert contador_archivo.leer(tmp_path / "falta.json") is None
    malo = tmp_path / "malo.json"
    malo.write_text("{no json", encoding="utf-8")
    assert contador_archivo.leer(malo) is None
