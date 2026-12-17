# SPDX-License-Identifier: AGPL-3.0-or-later
"""CSS y JS llevan ?v=<hash del release>: un release nuevo rompe la caché larga."""
import dataclasses
import re

from fastapi.testclient import TestClient

from src.infrastructure.config.version import DESCONOCIDA, version_estaticos
from src.infrastructure.fastapi.app import create_app


def _html(settings, tmp_path, commit):
    archivo = tmp_path / "VERSION"
    if commit:
        archivo.write_text(commit)
    app = create_app(dataclasses.replace(settings, archivo_version=archivo))
    return TestClient(app).get("/").text


def test_url_lleva_version_y_no_el_commit(settings, tmp_path):
    html = _html(settings, tmp_path, "a" * 40)
    assert re.search(r'/static/css/main\.css\?v=[0-9a-f]{10}"', html)
    assert re.search(r'/static/js/aviso\.js\?v=[0-9a-f]{10}"', html)
    assert "a" * 12 not in html


def test_versiones_distintas_por_commit():
    assert version_estaticos("a" * 40) != version_estaticos("b" * 40)


def test_sin_commit_la_url_queda_sin_version(settings, tmp_path):
    assert version_estaticos(DESCONOCIDA) == ""
    html = _html(settings, tmp_path, None)
    assert 'href="/static/css/main.css"' in html
