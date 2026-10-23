#!/usr/bin/env bash
# Smoke test de www-madygraf contra un servidor local (solo localhost, sin red externa).
# Uso: scripts/smoke.sh [http://127.0.0.1:8010]
# Sale con 0 solo si todas las respuestas coinciden con lo esperado.
set -euo pipefail

BASE="${1:-http://127.0.0.1:8010}"
NOTA="${NOTA:-un-anticapitalismo-del-siglo-xxi}"

case "$BASE" in
  http://127.0.0.1:*|http://localhost:*) ;;
  *) echo "Solo se admite localhost: $BASE" >&2; exit 2 ;;
esac

# SMOKE_HOST (opcional): se manda como cabecera Host, para probar el sitio por su dominio
# detrás del proxy (p. ej. SMOKE_HOST=madygraf.com contra 127.0.0.1:8010).
cabeceras=()
if [[ -n "${SMOKE_HOST:-}" ]]; then
  if ! [[ "$SMOKE_HOST" =~ ^[A-Za-z0-9.-]+$ ]]; then
    echo "SMOKE_HOST inválido (solo letras, números, puntos y guiones): $SMOKE_HOST" >&2
    exit 2
  fi
  cabeceras=(-H "Host: $SMOKE_HOST")
fi
# El POST de formulario sin SMTP responde 503. Si el servidor SÍ tiene SMTP, el POST
# enviaría un correo real. Por eso sólo se corre con SMOKE_SIN_SMTP=1, declarado a mano.
if [[ "${SMOKE_SIN_SMTP:-0}" != "1" ]]; then
  echo "Falta SMOKE_SIN_SMTP=1: confirmá que el servidor NO tiene SMTP configurado." >&2
  echo "Sin esa confirmación el POST de formulario podría enviar un correo real." >&2
  exit 2
fi

fallos=0

# Formularios apagados por defecto (FORMULARIOS_HABILITADOS=false): GET /contacto/ da 503.
# Con SMOKE_FORMULARIOS_HABILITADOS=1 se espera 200 (el servidor debe tener el flag en true).
if [[ "${SMOKE_FORMULARIOS_HABILITADOS:-0}" == "1" ]]; then
  esperado_formulario=200
else
  esperado_formulario=503
fi

verificar() {
  local metodo="$1" ruta="$2" esperado="$3" datos="${4:-}"
  local obtenido
  if [[ "$metodo" == "POST" ]]; then
    obtenido=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 ${cabeceras[@]+"${cabeceras[@]}"} -X POST --data "$datos" "$BASE$ruta")
  else
    obtenido=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 ${cabeceras[@]+"${cabeceras[@]}"} "$BASE$ruta")
  fi
  if [[ "$obtenido" == "$esperado" ]]; then
    echo "OK     $metodo $ruta -> $obtenido"
  else
    echo "FALLA  $metodo $ruta -> $obtenido (esperado $esperado)"
    fallos=$((fallos + 1))
  fi
}

verificar GET  "/"                       200
verificar GET  "/$NOTA/"                 200
verificar GET  "/prize/x"                410
verificar GET  "/wp-admin/"              404
verificar GET  "/wp-login.php"           404
verificar GET  "/contacto/"              "$esperado_formulario"
verificar POST "/contacto/"              503 "nombre=Prueba+smoke&email=smoke%40example.com&mensaje=Prueba+de+humo"

if [[ "$fallos" -eq 0 ]]; then
  echo "SMOKE OK"
else
  echo "SMOKE FALLÓ: $fallos verificación(es) no coinciden" >&2
  exit 1
fi
