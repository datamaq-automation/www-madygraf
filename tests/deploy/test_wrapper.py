# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de deploy/wrapper-ssh.sh (forced command). Sin SSH real: el stream va por stdin y el
instalador es un doble que anota su llamada y las variables sensibles que ve. Todo corre en una
carpeta temporal.

Además, el command= de authorized_keys.ejemplo se ejecuta tal como lo haría sshd: con `sh -c`,
con SSH_ORIGINAL_COMMAND en el entorno y el entorno del proceso exterior hostil."""

from __future__ import annotations

import fnmatch
import hashlib
import io
import os
import re
import shutil
import subprocess
import tarfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

RAIZ_REPO = Path(__file__).resolve().parents[2]
WRAPPER = RAIZ_REPO / "deploy" / "wrapper-ssh.sh"
AUTHORIZED_KEYS = RAIZ_REPO / "deploy" / "authorized_keys.ejemplo"
SUDOERS = RAIZ_REPO / "deploy" / "sudoers.ejemplo"
A = "a" * 40
RUTA_LIMPIA = "/usr/sbin:/usr/bin:/sbin:/bin"


@dataclass
class Caso:
    base: Path
    incoming: Path
    llamadas: Path  # sha que recibió el instalador doble
    visto: Path  # variables sensibles que ve el instalador doble
    instalador: Path


@pytest.fixture
def caso(tmp_path: Path) -> Caso:
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    llamadas = tmp_path / "llamadas.log"
    visto = tmp_path / "visto.txt"
    instalador = tmp_path / "instalador-doble"
    instalador.write_text(
        f'#!/bin/sh\necho "$1" >> "{llamadas}"\n'
        f'echo "LD_PRELOAD=${{LD_PRELOAD:-unset}}" >> "{visto}"\n'
        f'echo "BASH_ENV=${{BASH_ENV:-unset}}" >> "{visto}"\n'
        'exit "${FAKE_RC:-0}"\n',
        encoding="utf-8",
    )
    instalador.chmod(0o755)
    return Caso(tmp_path, incoming, llamadas, visto, instalador)


def _tar(miembros: Sequence[tuple[str, bytes | None, str | None]]) -> bytes:
    """Cada miembro es (nombre, contenido, destino_de_enlace).
    Con destino de enlace, el miembro es un enlace simbólico."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for nombre, contenido, enlace in miembros:
            info = tarfile.TarInfo(nombre)
            if enlace is not None:
                info.type = tarfile.SYMTYPE
                info.linkname = enlace
                tar.addfile(info)
                continue
            assert contenido is not None
            info.size = len(contenido)
            tar.addfile(info, io.BytesIO(contenido))
    return buffer.getvalue()


def _sumatoria(nombre: str, contenido: bytes) -> bytes:
    return f"{hashlib.sha256(contenido).hexdigest()}  {nombre}\n".encode()


def _paquete_valido(sha: str = A) -> bytes:
    nombre = f"madygraf-{sha}.tar.gz"
    contenido = b"ficticio-" * 10
    return _tar(
        [
            (nombre, contenido, None),
            (f"{nombre}.sha256", _sumatoria(nombre, contenido), None),
        ]
    )


def _argv(caso: Caso, sha: str, **extra: str) -> list[str]:
    """Como lo lanza authorized_keys: env -i con la configuración fijada en la línea."""
    variables = {
        "PATH": RUTA_LIMPIA,
        "SSH_ORIGINAL_COMMAND": sha,
        "MADY_INCOMING": str(caso.incoming),
        "MADY_INSTALADOR": str(caso.instalador),
        "MADY_USAR_SUDO": "0",
        "MADY_TIMEOUT_SEG": "10",
        **extra,
    }
    asignaciones = [f"{k}={v}" for k, v in variables.items()]
    return ["/usr/bin/env", "-i", *asignaciones, "/bin/bash", str(WRAPPER)]


def _correr(
    caso: Caso, stream: bytes, sha: str = A, **extra: str
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        _argv(caso, sha, **extra),
        input=stream,
        capture_output=True,
        timeout=60,
        check=False,
    )


def _llamadas(caso: Caso) -> list[str]:
    return caso.llamadas.read_text().split() if caso.llamadas.exists() else []


# --- Pedido, stream y paquete ---------------------------------------------------------------------


def test_paquete_valido_se_recibe_y_se_pasa_al_instalador(caso: Caso) -> None:
    resultado = _correr(caso, _paquete_valido())
    assert resultado.returncode == 0, resultado.stderr
    assert _llamadas(caso) == [A]
    assert (caso.incoming / f"madygraf-{A}.tar.gz").exists()
    assert (caso.incoming / f"madygraf-{A}.tar.gz.sha256").exists()


def test_fallo_del_instalador_limpia_incoming(caso: Caso) -> None:
    falla = caso.base / "falla"
    falla.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    falla.chmod(0o755)
    resultado = _correr(caso, _paquete_valido(), MADY_INSTALADOR=str(falla))
    assert resultado.returncode == 3
    assert list(caso.incoming.iterdir()) == []


@pytest.mark.parametrize(
    "sha",
    [
        "bash",
        "A" * 40,
        "a" * 39,
        "a" * 41,
        "a" * 40 + ";rm -rf /",
        "$(id)",
        "instalar " + A,
        "",
        "--revertir",
    ],
)
def test_pedido_invalido_sale_con_uso_sin_llamar_al_instalador(
    caso: Caso, sha: str
) -> None:
    resultado = _correr(caso, _paquete_valido(), sha=sha)
    assert resultado.returncode == 2, resultado.stderr
    assert _llamadas(caso) == []


def test_tar_con_un_archivo_extra_se_rechaza(caso: Caso) -> None:
    nombre = f"madygraf-{A}.tar.gz"
    stream = _tar(
        [
            (nombre, b"x", None),
            (f"{nombre}.sha256", _sumatoria(nombre, b"x"), None),
            ("extra.txt", b"sobra", None),
        ]
    )
    resultado = _correr(caso, stream)
    assert resultado.returncode == 1
    assert "exactamente dos" in resultado.stderr.decode()
    assert _llamadas(caso) == []


def test_tar_sin_el_sha256_se_rechaza(caso: Caso) -> None:
    nombre = f"madygraf-{A}.tar.gz"
    resultado = _correr(caso, _tar([(nombre, b"x", None), ("otro.txt", b"y", None)]))
    assert resultado.returncode == 1
    assert "exactamente" in resultado.stderr.decode()


def test_nombre_distinto_al_del_commit_se_rechaza(caso: Caso) -> None:
    resultado = _correr(caso, _paquete_valido(sha="b" * 40))
    assert resultado.returncode == 1
    assert "nombres del tar" in resultado.stderr.decode()
    assert _llamadas(caso) == []


def test_enlace_dentro_del_tar_se_rechaza(caso: Caso) -> None:
    nombre = f"madygraf-{A}.tar.gz"
    stream = _tar(
        [
            (nombre, None, "/etc/passwd"),
            (f"{nombre}.sha256", _sumatoria(nombre, b""), None),
        ]
    )
    resultado = _correr(caso, stream)
    assert resultado.returncode == 1
    assert "archivo regular" in resultado.stderr.decode()
    assert _llamadas(caso) == []


def test_ruta_insegura_no_escribe_fuera_de_incoming(caso: Caso) -> None:
    nombre = f"madygraf-{A}.tar.gz"
    stream = _tar(
        [
            ("../escape.txt", b"x", None),
            (f"{nombre}.sha256", _sumatoria(nombre, b"x"), None),
        ]
    )
    resultado = _correr(caso, stream)
    assert resultado.returncode == 1
    assert not (caso.base / "escape.txt").exists()
    assert not (caso.incoming.parent / "escape.txt").exists()


def test_stream_truncado_se_rechaza(caso: Caso) -> None:
    # Corte dentro de los datos del segundo miembro: tarfile rellena a bloques de 10 KB, así que
    # cortar a la mitad dejaría los dos miembros completos.
    resultado = _correr(caso, _paquete_valido()[:1600])
    assert resultado.returncode == 1
    assert _llamadas(caso) == []


def test_stream_que_excede_el_limite_se_rechaza(caso: Caso) -> None:
    stream = _paquete_valido()
    resultado = _correr(caso, stream, MADY_LIMITE_BYTES=str(len(stream) // 2))
    assert resultado.returncode == 1
    assert "excede el límite" in resultado.stderr.decode()
    assert _llamadas(caso) == []


def test_stream_que_no_termina_se_corta_por_tiempo(caso: Caso) -> None:
    error_log = caso.base / "error-tiempo.txt"
    with error_log.open("wb") as err:
        proceso = subprocess.Popen(
            _argv(caso, A, MADY_TIMEOUT_SEG="2"),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=err,
        )
        assert proceso.stdin is not None
        proceso.stdin.write(b"datos-incompletos")
        proceso.stdin.flush()
        # Sin cerrar stdin: el wrapper debe cortar por tiempo, no por EOF.
        try:
            codigo = proceso.wait(timeout=30)
        finally:
            if proceso.poll() is None:
                proceso.kill()
                proceso.wait()
            proceso.stdin.close()
    assert codigo == 1
    assert "tiempo agotado" in error_log.read_text()
    assert _llamadas(caso) == []


def test_entorno_hostil_no_se_usa(caso: Caso) -> None:
    """Como authorized_keys: el proceso exterior trae LD_PRELOAD, BASH_ENV y un PATH con trampas,
    y env -i los descarta antes de que corra el wrapper."""
    trampa = caso.base / "trampa"
    trampa.mkdir()
    marca = caso.base / "marca-trampa"
    for herramienta in ("tar", "head", "sha256sum", "sudo", "timeout"):
        falsa = trampa / herramienta
        falsa.write_text(
            f'#!/bin/sh\necho "{herramienta}" >> "{marca}"\nexit 1\n', encoding="utf-8"
        )
        falsa.chmod(0o755)
    marca_bash_env = caso.base / "marca-bash-env"
    bash_env = caso.base / "bash-env.sh"
    bash_env.write_text(f'echo bash-env >> "{marca_bash_env}"\n', encoding="utf-8")
    hostil = {
        **os.environ,
        "PATH": f"{trampa}:{os.environ['PATH']}",
        "LD_PRELOAD": str(caso.base / "no-existe.so"),
        "BASH_ENV": str(bash_env),
    }
    resultado = subprocess.run(
        _argv(caso, A),
        input=_paquete_valido(),
        capture_output=True,
        env=hostil,
        timeout=60,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr.decode()
    assert not marca.exists()
    assert not marca_bash_env.exists()
    assert _llamadas(caso) == [A]
    assert caso.visto.read_text().split() == ["LD_PRELOAD=unset", "BASH_ENV=unset"]


def test_invocacion_directa_con_path_hostil_reejecuta_limpio(caso: Caso) -> None:
    trampa = caso.base / "trampa"
    trampa.mkdir()
    marca = caso.base / "marca-trampa"
    falsa = trampa / "tar"
    falsa.write_text(f'#!/bin/sh\necho tar >> "{marca}"\nexit 1\n', encoding="utf-8")
    falsa.chmod(0o755)
    entorno = {
        "PATH": f"{trampa}:{RUTA_LIMPIA}",
        "SSH_ORIGINAL_COMMAND": A,
        "MADY_INCOMING": str(caso.incoming),
        "MADY_INSTALADOR": str(caso.instalador),
        "MADY_USAR_SUDO": "0",
    }
    resultado = subprocess.run(
        ["/bin/bash", str(WRAPPER)],
        input=_paquete_valido(),
        env=entorno,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr.decode()
    assert not marca.exists()


def test_configuracion_invalida_del_wrapper(caso: Caso) -> None:
    resultado = _correr(caso, _paquete_valido(), MADY_USAR_SUDO="2")
    assert resultado.returncode == 1
    assert _llamadas(caso) == []


# --- El command= real de authorized_keys.ejemplo, con sh -c como lo hace sshd ----------------------


def _command_de_authorized_keys() -> str:
    """Extrae el valor de command=\"...\" de la línea activa del ejemplo, deshaciendo \\\" como
    sshd. Si la línea no tiene command=, la prueba falla."""
    for linea in AUTHORIZED_KEYS.read_text(encoding="utf-8").splitlines():
        if linea.startswith("command="):
            crudo = re.match(r'command="((?:[^"\\]|\\.)*)"', linea)
            assert crudo is not None, "command= mal formado"
            return re.sub(r"\\(.)", r"\1", crudo.group(1))
    raise AssertionError("authorized_keys.ejemplo no tiene una línea command=")


def _command_para_caso(caso: Caso) -> str:
    """Sustituye las rutas de sistema por las de la carpeta temporal. Lo demás queda igual."""
    comando = _command_de_authorized_keys()
    cambios = {
        "/usr/local/sbin/deploy-madygraf-ssh-wrapper": str(WRAPPER),
        "MADY_INCOMING=/var/lib/deploy-madygraf/incoming": f"MADY_INCOMING={caso.incoming}",
        # Sin sudo real en la prueba: el instalador doble se llama directo. La regla de sudoers se
        # verifica aparte (patrón y visudo); en el servidor el wrapper sí usa sudo -n.
        "MADY_INSTALADOR=/usr/local/sbin/madygraf-install": (
            f"MADY_INSTALADOR={caso.instalador} MADY_USAR_SUDO=0"
        ),
    }
    for viejo, nuevo in cambios.items():
        assert comando.count(viejo) == 1, f"no se encontró {viejo} en command="
        comando = comando.replace(viejo, nuevo)
    return comando


def _sshd_como(
    caso: Caso, pedido: str, stream: bytes, extra_entorno: dict[str, str] | None = None
) -> subprocess.CompletedProcess[bytes]:
    """Lanza el command= como sshd: `sh -c <command>` con SSH_ORIGINAL_COMMAND en el entorno."""
    entorno = {
        "PATH": f"{caso.base / 'trampa'}:{os.environ['PATH']}",
        "SSH_ORIGINAL_COMMAND": pedido,
        "HOME": str(caso.base),
        "BASH_ENV": str(caso.base / "no-existe.sh"),
        **(extra_entorno or {}),
    }
    return subprocess.run(
        ["/bin/sh", "-c", _command_para_caso(caso)],
        input=stream,
        capture_output=True,
        env=entorno,
        timeout=60,
        check=False,
    )


def test_command_real_pasa_el_commit_al_instalador(caso: Caso) -> None:
    resultado = _sshd_como(caso, A, _paquete_valido())
    assert resultado.returncode == 0, resultado.stderr.decode()
    assert _llamadas(caso) == [A]


@pytest.mark.parametrize(
    "pedido",
    [
        A + "; id",
        "$(id)",
        A + '"',
        A + "'",
        "",
        "a" * 41,
        "a" * 39,
        A + " " + A,
        "`id`",
        A + "\n" + A,
        "*",
    ],
)
def test_command_real_rechaza_pedidos_hostiles(caso: Caso, pedido: str) -> None:
    # Cada caso debe salir con uso (2) y no llamar al instalador. Nada se ejecuta del pedido:
    # SSH_ORIGINAL_COMMAND llega como valor de variable, no como texto de comando.
    resultado = _sshd_como(caso, pedido, _paquete_valido())
    assert resultado.returncode == 2, resultado.stderr.decode()
    assert _llamadas(caso) == []
    assert not (caso.base / "pwned").exists()


def test_command_real_no_ejecuta_comandos_del_pedido(caso: Caso) -> None:
    marca = caso.base / "ejecutado"
    pedido = f"{A}; touch {marca}"
    resultado = _sshd_como(caso, pedido, _paquete_valido())
    assert resultado.returncode == 2
    assert not marca.exists()


def test_command_real_sin_pedido_sale_con_uso(caso: Caso) -> None:
    entorno = {
        "PATH": RUTA_LIMPIA,
        "HOME": str(caso.base),
    }
    resultado = subprocess.run(
        ["/bin/sh", "-c", _command_para_caso(caso)],
        input=_paquete_valido(),
        capture_output=True,
        env=entorno,
        timeout=60,
        check=False,
    )
    assert resultado.returncode == 2
    assert _llamadas(caso) == []


def test_command_real_descarta_variables_inyectadas(caso: Caso) -> None:
    # PermitUserEnvironment podría inyectar estas variables: env -i las descarta.
    resultado = _sshd_como(
        caso,
        A,
        _paquete_valido(),
        extra_entorno={"MADY_INSTALADOR": "/bin/true", "MADY_USAR_SUDO": "1"},
    )
    assert resultado.returncode == 0, resultado.stderr.decode()
    assert _llamadas(caso) == [A]


def test_command_real_tiene_las_opciones_que_pide_el_ejemplo() -> None:
    lineas = [
        linea
        for linea in AUTHORIZED_KEYS.read_text(encoding="utf-8").splitlines()
        if linea.startswith("command=")
    ]
    assert len(lineas) == 1
    linea = lineas[0]
    assert "no-pty" in linea and "no-port-forwarding" in linea
    assert "no-agent-forwarding" in linea and "no-X11-forwarding" in linea
    assert "SSH_ORIGINAL_COMMAND=" in linea, "env -i debe reenviar SSH_ORIGINAL_COMMAND"


# --- sudoers: el patrón solo admite 40 hexadecimales ----------------------------------------------


def _patron_sudo() -> str:
    for linea in SUDOERS.read_text(encoding="utf-8").splitlines():
        if linea.startswith("deploy-madygraf ALL"):
            return linea.split("NOPASSWD:", 1)[1].strip()
    raise AssertionError("sudoers.ejemplo no tiene la regla de la cuenta")


@pytest.mark.parametrize(
    "argumento,esperado",
    [
        ("a" * 40, True),
        ("0123456789abcdef" * 2 + "01234567", True),
        ("A" * 40, False),
        ("a" * 39, False),
        ("a" * 41, False),
        ("a" * 40 + ";id", False),
        ("--revertir", False),
        ("$(id)", False),
        ("", False),
    ],
)
def test_patron_sudoers_admite_solo_40_hex(argumento: str, esperado: bool) -> None:
    # Modelo con fnmatch de la regla sudo (ver LEEME: el sudo real no está probado aquí).
    _ruta, patron_argumento = _patron_sudo().split(" ", 1)
    assert fnmatch.fnmatchcase(argumento, patron_argumento) is esperado


@pytest.mark.skipif(
    shutil.which("visudo") is None and not os.path.exists("/usr/sbin/visudo"),
    reason="visudo no instalado",
)
def test_sudoers_de_ejemplo_es_sintaxis_valida() -> None:
    visudo = shutil.which("visudo") or "/usr/sbin/visudo"
    resultado = subprocess.run(
        [visudo, "-cf", str(SUDOERS)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr + resultado.stdout
