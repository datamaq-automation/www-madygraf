# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reglas de .github/workflows/desplegar-produccion.yml, leídas del YAML: solo a mano, solo main con etiqueta,
secretos solo en el job que despliega (detrás del environment), compuertas antes del envío y SSH con known_hosts fijado."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

RAIZ_REPO = Path(__file__).resolve().parents[2]
WORKFLOW = RAIZ_REPO / ".github" / "workflows" / "desplegar-produccion.yml"
SHA_ACCION = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


@pytest.fixture(scope="module")
def flujo() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def texto() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _disparadores(flujo: dict) -> dict:
    return flujo[True] if True in flujo else flujo["on"]


def _paso(job: dict, nombre: str) -> dict:
    for paso in job["steps"]:
        if paso.get("name", "").startswith(nombre):
            return paso
    raise AssertionError(f"no hay paso que empiece con '{nombre}'")


def test_solo_se_dispara_a_mano(flujo: dict) -> None:
    disparadores = _disparadores(flujo)
    assert list(disparadores.keys()) == ["workflow_dispatch"]
    assert "push" not in disparadores and "pull_request" not in disparadores


def test_permisos_minimos_a_nivel_del_workflow(flujo: dict) -> None:
    assert flujo["permissions"] == {"contents": "read", "actions": "read"}


def test_acciones_fijadas_por_sha(flujo: dict) -> None:
    usos = [p["uses"] for j in flujo["jobs"].values() for p in j.get("steps", []) if "uses" in p]
    assert usos
    for uso in usos:
        assert SHA_ACCION.match(uso), f"acción sin SHA fijado: {uso}"


def test_checkouts_no_guardan_credenciales(flujo: dict) -> None:
    for job in flujo["jobs"].values():
        for paso in job.get("steps", []):
            if paso.get("uses", "").startswith("actions/checkout@"):
                assert paso["with"]["persist-credentials"] is False


def test_environment_produccion_solo_en_el_job_que_despliega(flujo: dict) -> None:
    for nombre, job in flujo["jobs"].items():
        if nombre == "desplegar":
            assert job["environment"] == "produccion"
        else:
            assert "environment" not in job, f"el job {nombre} usa environment"


def test_secretos_solo_en_el_job_que_despliega(flujo: dict, texto: str) -> None:
    for nombre, job in flujo["jobs"].items():
        if nombre != "desplegar":
            assert "secrets." not in yaml.safe_dump(job), f"el job {nombre} usa secretos"
    secretos = set(re.findall(r"secrets\.([A-Z0-9_]+)", texto))
    assert secretos == {"PROD_SSH_KEY", "PROD_HOST", "PROD_PORT", "PROD_HOST_KEY"}


def test_unica_variable_es_el_sha_del_instalador(texto: str) -> None:
    assert set(re.findall(r"vars\.([A-Z0-9_]+)", texto)) == {"PROD_INSTALADOR_SHA256"}


def test_compuertas_exigen_main_y_etiqueta_anotada(flujo: dict, texto: str) -> None:
    run = _paso(flujo["jobs"]["compuertas"], "Falla si no es main").get("run", "")
    assert 'refs/heads/main' in run
    assert r"^v[0-9]{4}\.[0-9]{2}\.[0-9]{2}(-[0-9]+)?$" in run
    assert "cat-file -t" in run and '"tag"' in run


def test_ci_verde_del_mismo_sha_o_se_corre_el_ci(flujo: dict) -> None:
    assert flujo["jobs"]["ci"]["needs"] == "compuertas"
    assert flujo["jobs"]["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert "ci_verde" in flujo["jobs"]["ci"]["if"]


def test_paquete_se_arma_con_el_script_y_se_sube_con_el_sha(flujo: dict) -> None:
    job = flujo["jobs"]["paquete"]
    run = _paso(job, "Armar el paquete").get("run", "")
    assert "./scripts/armar-paquete.sh" in run and '"$GITHUB_SHA"' in run
    subida = [p for p in job["steps"] if "upload-artifact" in p.get("uses", "")][0]
    assert subida["with"]["name"] == "madygraf-paquete-${{ github.sha }}"


def test_desplegar_necesita_compuertas_y_paquete(flujo: dict) -> None:
    assert set(flujo["jobs"]["desplegar"]["needs"]) == {"compuertas", "paquete"}


def test_concurrencia_sin_cancelar(flujo: dict) -> None:
    concurrencia = flujo["jobs"]["desplegar"]["concurrency"]
    assert concurrencia == {"group": "deploy-produccion", "cancel-in-progress": False}


def test_compuertas_antes_del_ssh_y_secretos_antes_de_la_red(flujo: dict) -> None:
    pasos = [p.get("name", "") for p in flujo["jobs"]["desplegar"]["steps"]]
    ssh = next(i for i, n in enumerate(pasos) if n.startswith("Enviar el paquete"))
    instalador = next(i for i, n in enumerate(pasos) if n.startswith("Verificar que el instalador"))
    secretos = next(i for i, n in enumerate(pasos) if n.startswith("Verificar que están los secretos"))
    base = next(i for i, n in enumerate(pasos) if n.startswith("Línea base"))
    assert instalador < secretos < base < ssh


def test_verificacion_posterior_despues_del_ssh(flujo: dict) -> None:
    pasos = [p.get("name", "") for p in flujo["jobs"]["desplegar"]["steps"]]
    ssh = next(i for i, n in enumerate(pasos) if n.startswith("Enviar el paquete"))
    posterior = next(i for i, n in enumerate(pasos) if n.startswith("Verificación posterior"))
    assert posterior > ssh


def test_ssh_con_known_hosts_fijado_y_sin_keyscan(texto: str) -> None:
    assert "StrictHostKeyChecking=yes" in texto
    assert "StrictHostKeyChecking=no" not in texto
    assert "StrictHostKeyChecking=accept-new" not in texto
    assert "ssh-keyscan" not in texto
    assert "UserKnownHostsFile=" in texto
    assert "deploy-madygraf@$PROD_HOST" in texto


def test_sin_set_x_en_el_flujo(texto: str) -> None:
    assert "set -x" not in texto


def test_llave_en_runner_temp_600_y_se_borra_siempre(flujo: dict, texto: str) -> None:
    assert "$RUNNER_TEMP/ssh" in texto
    assert "chmod 600" in texto and "umask 077" in texto
    borrado = _paso(flujo["jobs"]["desplegar"], "Borrar la clave")
    assert borrado["if"] == "always()"


def test_mensaje_de_rollback_al_fallar_despues_de_instalar(texto: str) -> None:
    assert "decidir rollback (madygraf-install --revertir)" in texto
