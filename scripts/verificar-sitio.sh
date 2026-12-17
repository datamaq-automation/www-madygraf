#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Verifica un sitio de Madygraf (producción o ensayo) con pedidos GET de solo lectura.
# No envía formularios ni modifica nada. Sale con 0 si todo coincide y con 1 si algo falla.
# Modelo: www-madypack/scripts/verificar-sitio.sh (versión reducida para este sitio).
#
# Uso: scripts/verificar-sitio.sh <url-base>
#   Ejemplo: scripts/verificar-sitio.sh https://madygraf.com
#
# Comprueba: / en 200; /salud en 200 con "estado":"ok"; /prize/x en 410 (spam, sin contenido);
# /ruta-inexistente/ en 404; y dos redirecciones 301 reales de data/redirects.yml (URLs viejas de WordPress).
# No usa smoke.sh: ese script envía un POST (formulario) y no se corre contra producción.
set -euo pipefail

BASE="${1:-}"
[ -n "$BASE" ] || { echo "uso: $0 <url-base>" >&2; exit 2; }
BASE="${BASE%/}"

CURL=(curl -4 -s -m 20 --connect-timeout 5 --retry 2 --retry-delay 1)
OK=0
FALLAS=0
ok() { printf '  ok     %s\n' "$1"; OK=$((OK + 1)); }
falla() { printf '  FALLA  %s\n' "$1"; FALLAS=$((FALLAS + 1)); }

# comprobar <ruta> <código esperado>: solo el código de estado.
comprobar() {
  local ruta="$1" esperado="$2" c
  c="$("${CURL[@]}" -o /dev/null -w '%{http_code}' "$BASE$ruta" || true)"
  if [ "$c" = "$esperado" ]; then ok "$ruta -> $esperado"; else falla "$ruta: se esperaba $esperado y dio ${c:-sin respuesta}"; fi
}

# redirige <ruta vieja> <ruta nueva>: 301 y Location que termina en la ruta nueva.
redirige() {
  local ruta="$1" nueva="$2" salida c destino
  salida="$("${CURL[@]}" -o /dev/null -w '%{http_code}|%{redirect_url}' "$BASE$ruta" || true)"
  c="${salida%%|*}"
  destino="${salida#*|}"
  if [ "$c" = "301" ] && [ "$destino" = "$BASE$nueva" ]; then
    ok "$ruta -> 301 $nueva"
  else
    falla "$ruta: se esperaba 301 a $nueva y dio ${c:-sin respuesta} ${destino:-}"
  fi
}

echo "== $BASE"
comprobar "/" 200
comprobar "/prize/x" 410
comprobar "/ruta-inexistente/" 404
redirige "/wp-content/uploads/2015/11/301-rotativa.jpg" "/static/uploads/2015/11/301-rotativa.jpg"
redirige "/site/wp-content/uploads/2015/11/CTP.jpg" "/static/uploads/2015/11/CTP.jpg"

salud="$("${CURL[@]}" "$BASE/salud" || true)"
if printf '%s' "$salud" | grep -q '"estado":"ok"'; then ok "/salud informa estado ok"; else falla "/salud no informa estado ok"; fi

echo "== resultado: $OK ok, $FALLAS fallas"
[ "$FALLAS" -eq 0 ]
