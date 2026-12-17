# SPDX-License-Identifier: AGPL-3.0-or-later
"""La página de Tecnología conserva el video de WordPress como enlace de texto."""
import pytest
from fastapi.testclient import TestClient

from src.application.limite import LimitadorPorIP
from src.infrastructure.config.settings import RAIZ
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para


@pytest.fixture(scope="module")
def cliente_real() -> TestClient:
    settings = settings_para(RAIZ / "data" / "content", RAIZ / "data" / "redirects.yml")
    return TestClient(create_app(settings, limitador=LimitadorPorIP()))


def test_tecnologia_enlaza_al_video_de_vimeo(cliente_real):
    html = cliente_real.get("/tecnologia/").text
    assert 'href="https://vimeo.com/145597140"' in html
    assert "Ver video" in html
