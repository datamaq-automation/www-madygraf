"""Contador agregado de formularios: fronteras de día, retención, claves, errores y concurrencia.

Contrato: docs/contador-formularios.md (repo parte-diario). Nada personal debe llegar al archivo.
"""

import json
import os
import stat
import threading
from datetime import datetime, timedelta, timezone

import pytest

from src.adapters import contador_archivo
from src.application.contador_formularios import (
    RETENCION_DIAS,
    ZONA,
    ContadorFormularios,
    clave_contador,
    dia_de,
)


def reloj_fijo(ahora_local: datetime):
    """Reloj que devuelve siempre la misma fecha/hora local de Argentina."""
    cursor = {"t": ahora_local.replace(tzinfo=ZONA)}
    return lambda: cursor["t"], cursor


def contador_con(ahora_local: datetime, escritor=None):
    reloj, cursor = reloj_fijo(ahora_local)
    escrituras: list[dict] = []
    contador = ContadorFormularios(escritor or escrituras.append, reloj=reloj)
    return contador, cursor, escrituras


# --- claves ----------------------------------------------------------------------

@pytest.mark.parametrize("clave", ["contacto", "cotizacion", "a", "a-b_1", "x" * 32])
def test_clave_valida_se_conserva(clave):
    assert clave_contador(clave) == clave


@pytest.mark.parametrize(
    "clave", ["cotización", "Contacto", "_x", "-x", "x" * 33, "", "a@b.com", "a b", "x/../y"]
)
def test_clave_invalida_se_normaliza_a_otro(clave):
    assert clave_contador(clave) == "otro"


# --- día (hora de Argentina) -----------------------------------------------------

def test_dia_usa_hora_de_argentina_no_utc():
    # 02:59 UTC del 24 es 23:59 del 23 en Argentina (UTC-3).
    assert dia_de(datetime(2026, 11, 24, 2, 59, tzinfo=timezone.utc)) == "2026-11-23"
    assert dia_de(datetime(2026, 11, 24, 3, 0, tzinfo=timezone.utc)) == "2026-11-24"


def test_evento_de_23_59_cuenta_en_el_dia_viejo_y_de_00_01_en_el_nuevo():
    contador, cursor, _ = contador_con(datetime(2026, 11, 23, 23, 59))
    contador.registrar("contacto", "enviado")
    cursor["t"] = datetime(2026, 11, 24, 0, 1, tzinfo=ZONA)
    contador.registrar("contacto", "enviado")
    instantanea = contador.instantanea(cursor["t"])
    assert instantanea["dias"]["2026-11-23"]["enviados"] == 1
    assert instantanea["dias"]["2026-11-24"]["enviados"] == 1


# --- conteos ---------------------------------------------------------------------

def test_cuenta_enviados_fallidos_por_formulario_y_bloqueos():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.registrar("contacto", "enviado")
    contador.registrar("contacto", "enviado")
    contador.registrar("cotizacion", "fallido")
    contador.registrar("contacto", "tope")
    contador.registrar("contacto", "limite")
    contador.registrar("contacto", "limite")
    dia = contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]
    assert dia["enviados"] == 2
    assert dia["fallidos"] == 1
    assert dia["por_formulario"] == {
        "contacto": {"enviados": 2, "fallidos": 0},
        "cotizacion": {"enviados": 0, "fallidos": 1},
    }
    assert dia["bloqueados"] == {"tope": 1, "limite": 2}


def test_resultado_desconocido_no_cuenta_nada():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.registrar("contacto", "texto libre del visitante")
    assert contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]["enviados"] == 0


def test_clave_no_valida_se_cuenta_como_otro_y_no_aparece_el_texto():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.registrar("juan.perez@ejemplo.com", "enviado")
    texto = json.dumps(contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA)))
    assert "otro" in texto
    assert "@" not in texto and "perez" not in texto


# --- escritura: cuándo se escribe ------------------------------------------------

def test_al_arrancar_escribe_aunque_no_haya_eventos():
    contador, _, escrituras = contador_con(datetime(2026, 11, 23, 10, 0))
    assert contador.sincronizar() is True
    dias = escrituras[0]["dias"]
    assert "2026-11-22" in dias and "2026-11-23" in dias  # ayer y hoy, en cero


def test_sin_cambios_no_vuelve_a_escribir_el_mismo_dia():
    contador, _, escrituras = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.sincronizar()
    assert contador.sincronizar() is False
    assert len(escrituras) == 1


def test_un_evento_marca_pendiente_y_se_escribe():
    contador, _, escrituras = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.sincronizar()
    contador.registrar("contacto", "enviado")
    assert contador.sincronizar() is True
    assert escrituras[-1]["dias"]["2026-11-23"]["enviados"] == 1


def test_cambio_de_dia_sin_eventos_reescribe_con_el_dia_de_ayer():
    contador, cursor, escrituras = contador_con(datetime(2026, 11, 23, 23, 0))
    contador.registrar("contacto", "enviado")
    contador.sincronizar()
    cursor["t"] = datetime(2026, 11, 24, 0, 5, tzinfo=ZONA)  # nadie envió: solo cambió el día
    assert contador.sincronizar() is True
    ultimo = escrituras[-1]["dias"]
    assert ultimo["2026-11-23"]["enviados"] == 1  # ayer queda con su conteo
    assert "2026-11-24" in ultimo


# --- retención -------------------------------------------------------------------

def test_retiene_35_dias_y_descarta_los_anteriores():
    hoy = datetime(2026, 11, 23, 10, 0)
    contador, _, _ = contador_con(hoy)
    viejo = (hoy - timedelta(days=RETENCION_DIAS)).date().isoformat()  # 35 días atrás: se va
    dentro = (hoy - timedelta(days=RETENCION_DIAS - 1)).date().isoformat()  # 34 días atrás: queda
    contador.cargar({"version": 1, "dias": {viejo: {"enviados": 9}, dentro: {"enviados": 3}}})
    dias = contador.instantanea(hoy.replace(tzinfo=ZONA))["dias"]
    assert viejo not in dias
    assert dias[dentro]["enviados"] == 3


# --- carga previa ----------------------------------------------------------------

def test_reinicio_conserva_los_conteos_del_dia():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.cargar({"version": 1, "dias": {"2026-11-23": {"enviados": 5, "fallidos": 1, "por_formulario": {}, "bloqueados": {"tope": 0, "limite": 0}}}})
    dia = contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]
    assert dia["enviados"] == 5 and dia["fallidos"] == 1


@pytest.mark.parametrize("datos", [None, "no es dict", {"version": 2, "dias": {}}, {"version": 1, "dias": "x"}])
def test_carga_invalida_empieza_vacio(datos):
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))
    contador.cargar(datos)
    assert contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]["enviados"] == 0


# --- errores: nunca romper ni demorar -------------------------------------------

def test_error_al_escribir_se_ignora_y_se_reintenta():
    intentos = []

    def escritor_roto(datos):
        intentos.append(datos)
        raise OSError("disco lleno")

    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0), escritor=escritor_roto)
    assert contador.sincronizar() is False  # no lanza
    assert contador.sincronizar() is False  # sigue pendiente: reintenta
    assert len(intentos) == 2


def test_error_del_reloj_no_rompe_el_registro():
    def reloj_roto():
        raise RuntimeError("reloj")

    contador = ContadorFormularios(lambda datos: None, reloj=reloj_roto)
    contador.registrar("contacto", "enviado")  # no lanza
    assert contador.sincronizar() is False


def test_escritura_fallida_no_pierde_lo_contado():
    fallar = {"v": True}
    escrituras = []

    def escritor(datos):
        if fallar["v"]:
            raise OSError("sin permiso")
        escrituras.append(datos)

    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0), escritor=escritor)
    contador.registrar("contacto", "enviado")
    contador.sincronizar()
    fallar["v"] = False
    assert contador.sincronizar() is True
    assert escrituras[-1]["dias"]["2026-11-23"]["enviados"] == 1


# --- concurrencia ----------------------------------------------------------------

def test_registros_concurrentes_no_pierden_conteos():
    contador, _, _ = contador_con(datetime(2026, 11, 23, 10, 0))

    def trabajo():
        for _ in range(500):
            contador.registrar("contacto", "enviado")

    hilos = [threading.Thread(target=trabajo) for _ in range(8)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    dia = contador.instantanea(datetime(2026, 11, 23, 12, tzinfo=ZONA))["dias"]["2026-11-23"]
    assert dia["enviados"] == 4000
    assert dia["por_formulario"]["contacto"]["enviados"] == 4000


# --- adaptador de archivo --------------------------------------------------------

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
