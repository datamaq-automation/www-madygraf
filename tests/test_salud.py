"""GET /salud: lo que consulta el instalador. Solo estado y commit, nada más."""

from fastapi.testclient import TestClient

from src.infrastructure.config.settings import Settings
from src.infrastructure.config.version import DESCONOCIDA, leer_commit
from src.infrastructure.fastapi.app import create_app
from tests.conftest import settings_para

A = "a" * 40


def _cliente(settings: Settings, archivo_version) -> TestClient:
    con_version = Settings(**{**settings.__dict__, "archivo_version": archivo_version})
    return TestClient(create_app(con_version))


def test_salud_devuelve_el_commit_del_archivo_version(settings, tmp_path):
    version = tmp_path / "VERSION"
    version.write_text(A + "\n", encoding="utf-8")
    respuesta = _cliente(settings, version).get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok", "commit": A}


def test_salud_sin_archivo_version_dice_desconocida(settings, tmp_path):
    respuesta = _cliente(settings, tmp_path / "no-existe").get("/salud")
    assert respuesta.json() == {"estado": "ok", "commit": DESCONOCIDA}


def test_version_que_no_es_un_commit_no_se_expone(settings, tmp_path):
    version = tmp_path / "VERSION"
    version.write_text("bash; id\n", encoding="utf-8")
    respuesta = _cliente(settings, version).get("/salud")
    assert respuesta.json() == {"estado": "ok", "commit": DESCONOCIDA}


def test_leer_commit_rechaza_mayusculas_y_longitud_incorrecta(tmp_path):
    for contenido in ["A" * 40, "a" * 39, "a" * 41, ""]:
        archivo = tmp_path / "VERSION"
        archivo.write_text(contenido, encoding="utf-8")
        assert leer_commit(archivo) == DESCONOCIDA


def test_salud_no_es_capturada_por_el_catch_all(settings, tmp_path):
    version = tmp_path / "VERSION"
    version.write_text(A, encoding="utf-8")
    respuesta = _cliente(settings, version).get("/salud")
    assert respuesta.headers["content-type"].startswith("application/json")
