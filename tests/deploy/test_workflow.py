# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reglas del workflow ci.yml, leídas del YAML: acciones fijadas, secretos solo en el despliegue,
despliegue apagado por defecto y transporte SSH con la clave validada."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

RAIZ_REPO = Path(__file__).resolve().parents[2]
WORKFLOW = RAIZ_REPO / ".github" / "workflows" / "ci.yml"
SHA_ACCION = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


@pytest.fixture(scope="module")
def flujo() -> dict:
    datos = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return datos


def _pasos(job: dict) -> list[dict]:
    return job["steps"]


def _run_de(job: dict, nombre: str) -> str:
    for paso in _pasos(job):
        if paso.get("name") == nombre:
            return paso["run"]
    raise AssertionError(f"no hay paso '{nombre}'")


def test_permisos_minimos_a_nivel_del_workflow(flujo: dict) -> None:
    assert flujo["permissions"] == {"contents": "read"}


def test_todas_las_acciones_estan_fijadas_por_sha(flujo: dict) -> None:
    usos = [
        paso["uses"]
        for job in flujo["jobs"].values()
        for paso in _pasos(job)
        if "uses" in paso
    ]
    assert usos, "el workflow no usa acciones"
    for uso in usos:
        assert SHA_ACCION.match(uso), f"acción sin SHA fijado: {uso}"


def test_checkouts_no_guardan_credenciales(flujo: dict) -> None:
    for job in flujo["jobs"].values():
        for paso in _pasos(job):
            if paso.get("uses", "").startswith("actions/checkout@"):
                assert paso["with"]["persist-credentials"] is False


def test_pytest_y_ci_local_se_ejecutan_con_hashes(flujo: dict) -> None:
    ci = flujo["jobs"]["ci"]
    instalaciones = [p["run"] for p in _pasos(ci) if "pip install" in p.get("run", "")]
    assert any("requirements-pip.txt" in r for r in instalaciones)
    assert any("requirements.txt" in r for r in instalaciones)
    for r in instalaciones:
        assert "--only-binary=:all:" in r and "--require-hashes" in r
    assert any(p.get("run") == "./scripts/ci.sh" for p in _pasos(ci))


def test_auditoria_de_dependencias_es_informativa_y_nada_depende_de_ella(flujo: dict) -> None:
    auditoria = flujo["jobs"]["auditoria-dependencias"]
    assert auditoria["permissions"] == {"contents": "read"}
    pasos_auditoria = [p for p in _pasos(auditoria) if "pip-audit" in p.get("run", "")]
    assert pasos_auditoria and all(p.get("continue-on-error") is True for p in pasos_auditoria)
    for nombre, job in flujo["jobs"].items():
        necesita = job.get("needs", [])
        necesita = [necesita] if isinstance(necesita, str) else necesita
        assert "auditoria-dependencias" not in necesita, nombre


def test_paquete_se_arma_con_el_script_reproducible(flujo: dict) -> None:
    run = _run_de(
        flujo["jobs"]["paquete"], "Armar el paquete con scripts/armar-paquete.sh (reproducible)"
    )
    assert "./scripts/armar-paquete.sh" in run
    assert '"$GITHUB_SHA"' in run
    # El armado a mano (tar -czf) no es reproducible: no debe quedar en el workflow.
    assert "tar -czf" not in WORKFLOW.read_text(encoding="utf-8")


def test_ci_corre_en_main_y_en_cualquier_pull_request(flujo: dict) -> None:
    disparadores = flujo[True] if True in flujo else flujo["on"]
    assert disparadores["push"]["branches"] == ["main"]
    assert disparadores["pull_request"] is None
    assert "workflow_call" in disparadores


def test_paquete_del_ci_y_manual_del_mismo_commit_dan_el_mismo_sha256(tmp_path: Path) -> None:
    """El CI y el armado a mano usan el mismo script: dos corridas sobre el mismo commit dan el mismo SHA256."""
    clon = tmp_path / "clon"
    subprocess.run(
        ["git", "clone", "--quiet", "--no-local", str(RAIZ_REPO), str(clon)], check=True
    )
    sumas = []
    for corrida in ("uno", "dos"):
        salida = tmp_path / corrida
        salida.mkdir()
        resultado = subprocess.run(
            ["./scripts/armar-paquete.sh", str(salida)],
            cwd=clon,
            check=True,
            capture_output=True,
            text=True,
        )
        sumas.append(resultado.stdout.split()[0])
    assert sumas[0] == sumas[1]
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=clon, check=True, capture_output=True, text=True
    ).stdout.strip()
    assert (tmp_path / "uno" / f"madygraf-{commit}.tar.gz").is_file()


def test_sin_secretos_ni_environments_en_el_ci(flujo: dict) -> None:
    """Sin despliegue en el CI: ningún job usa secretos ni environments (el CD va aparte, con environment revisado)."""
    texto = WORKFLOW.read_text(encoding="utf-8")
    assert "secrets." not in texto
    for nombre, job in flujo["jobs"].items():
        assert "environment" not in job, f"el job {nombre} usa environment"
    assert "desplegar" not in flujo["jobs"]


def test_gitleaks_es_bloqueante_y_fijado(flujo: dict) -> None:
    job = flujo["jobs"]["escaneo-secretos"]
    assert "continue-on-error" not in job
    run = _run_de(job, "gitleaks sobre todo el historial")
    assert job["steps"][1]["env"]["GITLEAKS_VERSION"] == "8.30.1"
    assert job["steps"][1]["env"]["GITLEAKS_SHA256"] == "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
    assert "--exit-code 1" in run
    assert "sha256sum --check --strict" in run
