"""La configuración por defecto (data/) arranca y sirve la portada."""

from fastapi.testclient import TestClient

from src.infrastructure.config.settings import Settings
from src.infrastructure.fastapi.app import create_app


def test_data_por_defecto_arranca_y_sirve_inicio():
    cliente = TestClient(create_app(Settings.desde_entorno()))
    assert cliente.get("/").status_code == 200
    assert cliente.get("/prize/x").status_code == 410
