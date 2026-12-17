# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adjuntos migrados de WordPress: se sirven en su ruta original con el tipo correcto."""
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


@pytest.mark.parametrize(
    "ruta, tipo",
    [
        ("/wp-content/uploads/2015/11/bg01.jpg", "image/jpeg"),
        ("/wp-content/uploads/2015/11/logo-MG.png", "image/png"),
        ("/wp-content/uploads/2015/10/partner-Claro.jpg", "image/jpeg"),
        ("/wp-content/uploads/2020/05/protocolo.pdf", "application/pdf"),
    ],
)
def test_adjunto_migrado_responde_200_con_su_tipo(cliente_real, ruta, tipo):
    respuesta = cliente_real.get(ruta)
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == tipo


@pytest.mark.parametrize(
    "ruta",
    [
        "/wp-content/uploads/2015/11/mady-corte.jpg",
        "/wp-content/uploads/2018/12/support_madygraf.mp4",
        "/wp-content/uploads/woocommerce-placeholder.png",
    ],
)
def test_adjunto_excluido_responde_404(cliente_real, ruta):
    assert cliente_real.get(ruta, follow_redirects=False).status_code == 404
