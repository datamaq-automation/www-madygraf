#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# instalar.sh: despliegue atómico de un release de www-madygraf (ver deploy/LEEME.md).
#
# Lo llama deploy/wrapper-ssh.sh por sudo, con un único argumento: el commit. El wrapper ya valida
# el pedido, pero este script vuelve a validar todo: no confía en quien lo llama.
# Los paquetes llegan a $MADY_INCOMING como madygraf-<commit>.tar.gz y su .sha256.
#
# Uso:
#   instalar.sh <commit de 40 caracteres hexadecimales>   despliega ese commit
#   instalar.sh --revertir                                vuelve al release anterior (solo root)
#
# La app NO se expone al público: deja el servicio escuchando en 127.0.0.1. Quien enruta el
# tráfico es el vhost de Apache, y eso lo cambia una persona a mano (ver deploy/LEEME.md).
set -euo pipefail

# Entorno fijo: nada heredado (PATH, BASH_ENV, LD_PRELOAD...) influye en lo que se ejecuta.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
unset BASH_ENV ENV LD_PRELOAD LD_LIBRARY_PATH CDPATH GLOBIGNORE

# ---------------------------------------------------------------------------------------------
# Configuración. Se toma del entorno o de /etc/www-madygraf/instalar.env (root). Sin valores por
# defecto que apunten a un servidor real: MADY_RAIZ, MADY_SERVICIO y MADY_PUERTO son obligatorias.
# ---------------------------------------------------------------------------------------------
MADY_RAIZ="${MADY_RAIZ:-}"            # /opt/www-madygraf
MADY_SERVICIO="${MADY_SERVICIO:-}"    # madygraf-web.service
MADY_PUERTO="${MADY_PUERTO:-}"        # 8010 (loopback)
MADY_INCOMING="${MADY_INCOMING:-}"    # por defecto $MADY_RAIZ/incoming
MADY_CONSERVAR="${MADY_CONSERVAR:-5}" # releases viejos que se conservan además del actual
MADY_PYTHON="${MADY_PYTHON:-python3.12}"
MADY_SYSTEMCTL="${MADY_SYSTEMCTL:-/usr/bin/systemctl}"
MADY_USAR_SUDO="${MADY_USAR_SUDO:-1}" # 1: systemctl con "sudo -n" (regla de sudoers acotada)
MADY_SALUD_URL="${MADY_SALUD_URL:-}"  # por defecto http://127.0.0.1:$MADY_PUERTO/salud
MADY_SALUD_HOST="${MADY_SALUD_HOST:-madygraf.com}" # Host que manda el chequeo; así no depende de ALLOWED_HOSTS
MADY_REINTENTOS="${MADY_REINTENTOS:-15}"
MADY_ESPERA="${MADY_ESPERA:-2}"

die() { echo "instalar: $*" >&2; exit 1; }

# Configuración desde un archivo de root. Antes de leerlo (source) se verifica dueño, grupo y que
# ni grupo ni otros puedan escribirlo: si no, se aborta. Las variables MADY_UID_CONFIG y
# MADY_GID_CONFIG existen solo para las pruebas (en el servidor son 0).
MADY_CONFIG_DEFAULT="/etc/www-madygraf/instalar.env"

verificar_config() {
  local archivo="$1" datos uid gid modo
  if [ ! -f "$archivo" ] || [ -L "$archivo" ]; then
    die "la configuración $archivo no es un archivo regular"
  fi
  datos="$(stat -c '%u %g %a' -- "$archivo")" || die "no se pudo leer la configuración $archivo"
  read -r uid gid modo <<< "$datos"
  [ "$uid" = "${MADY_UID_CONFIG:-0}" ] || die "la configuración no pertenece al dueño esperado"
  [ "$gid" = "${MADY_GID_CONFIG:-0}" ] || die "la configuración no pertenece al grupo esperado"
  if (( (8#$modo & 022) != 0 )); then
    die "la configuración es escribible por grupo u otros"
  fi
}

if [ -n "${MADY_CONFIG:-}" ]; then
  verificar_config "$MADY_CONFIG"
  # shellcheck source=/dev/null
  . "$MADY_CONFIG"
elif [ -e "$MADY_CONFIG_DEFAULT" ]; then
  verificar_config "$MADY_CONFIG_DEFAULT"
  # shellcheck source=/dev/null
  . "$MADY_CONFIG_DEFAULT"
fi

uso() {
  echo "uso: instalar <commit de 40 caracteres hexadecimales> | instalar --revertir" >&2
  exit 2
}

# --- Pedido: un commit o --revertir, nada más ------------------------------------------------------
[ "$#" -eq 1 ] || uso
modo=instalar
commit=""
if [ "$1" = "--revertir" ]; then
  modo=revertir
elif [[ "$1" =~ ^[0-9a-f]{40}$ ]]; then
  commit="$1"
else
  uso
fi

# --- Validación de la configuración --------------------------------------------------------------
[[ "$MADY_RAIZ" =~ ^/[A-Za-z0-9/._-]+$ ]] || die "MADY_RAIZ debe ser una ruta absoluta simple"
[[ "$MADY_RAIZ" != *"/../"* && "$MADY_RAIZ" != */.. ]] || die "MADY_RAIZ no puede tener '..'"
[[ "$MADY_SERVICIO" =~ ^[A-Za-z0-9@._-]+\.service$ ]] || die "MADY_SERVICIO debe terminar en .service"
if ! [[ "$MADY_PUERTO" =~ ^[0-9]+$ ]] || [ "$MADY_PUERTO" -lt 1 ] || [ "$MADY_PUERTO" -gt 65535 ]; then
  die "MADY_PUERTO debe ser un número de puerto"
fi
[[ "$MADY_CONSERVAR" =~ ^[1-9][0-9]*$ ]] || die "MADY_CONSERVAR debe ser un entero positivo"
[[ "$MADY_REINTENTOS" =~ ^[1-9][0-9]*$ ]] || die "MADY_REINTENTOS debe ser un entero positivo"
[[ "$MADY_ESPERA" =~ ^[0-9]+$ ]] || die "MADY_ESPERA debe ser un entero"
[[ "$MADY_SYSTEMCTL" =~ ^/[A-Za-z0-9/._-]+$ ]] || die "MADY_SYSTEMCTL debe ser una ruta absoluta"
[[ "$MADY_USAR_SUDO" == "0" || "$MADY_USAR_SUDO" == "1" ]] || die "MADY_USAR_SUDO debe ser 0 o 1"
if ! [[ "$MADY_PYTHON" =~ ^[A-Za-z0-9._/-]+$ ]] || ! command -v "$MADY_PYTHON" >/dev/null 2>&1; then
  die "no se encontró MADY_PYTHON ($MADY_PYTHON)"
fi
[ -x "$MADY_SYSTEMCTL" ] || die "no existe MADY_SYSTEMCTL ($MADY_SYSTEMCTL)"
command -v curl >/dev/null 2>&1 || die "hace falta curl"
command -v flock >/dev/null 2>&1 || die "hace falta flock"

MADY_INCOMING="${MADY_INCOMING:-$MADY_RAIZ/incoming}"
[[ "$MADY_INCOMING" =~ ^/[A-Za-z0-9/._-]+$ ]] || die "MADY_INCOMING debe ser una ruta absoluta simple"
if [ -z "$MADY_SALUD_URL" ]; then
  MADY_SALUD_URL="http://127.0.0.1:$MADY_PUERTO/salud"
fi
[[ "$MADY_SALUD_URL" =~ ^http://127\.0\.0\.1:[0-9]+/salud$ ]] \
  || die "MADY_SALUD_URL debe apuntar a 127.0.0.1 y a /salud"
[[ "$MADY_SALUD_HOST" =~ ^[A-Za-z0-9.-]+$ ]] \
  || die "MADY_SALUD_HOST debe ser un nombre de host simple"

RELEASES="$MADY_RAIZ/releases"
CURRENT="$MADY_RAIZ/current"
VENV="$MADY_RAIZ/venv"
ANTERIOR_REG="$MADY_RAIZ/.anterior"  # el release que estaba activo antes del último despliegue
nombre="madygraf-$commit.tar.gz"
paquete="$MADY_INCOMING/$nombre"
sumfile="$paquete.sha256"

mkdir -p "$MADY_RAIZ" "$RELEASES"
exec 9>"$MADY_RAIZ/.despliegue.lock"
flock -n 9 || die "hay otro despliegue en curso"

if [ -e "$CURRENT" ] && [ ! -L "$CURRENT" ]; then
  die "$CURRENT existe y no es un enlace: revisar a mano"
fi

# --- Funciones compartidas por los dos modos -----------------------------------------------------
activar() {
  # mv -T sobre el mismo sistema de archivos: el cambio de enlace es atómico.
  ln -sfn "$RELEASES/$1" "$MADY_RAIZ/current.nuevo"
  mv -Tf "$MADY_RAIZ/current.nuevo" "$CURRENT"
}

reiniciar() {
  local prefijo=()
  if [ "$MADY_USAR_SUDO" = "1" ]; then
    prefijo=(sudo -n)
  fi
  ${prefijo[@]+"${prefijo[@]}"} "$MADY_SYSTEMCTL" restart "$MADY_SERVICIO"
}

verificar_salud() {
  # Espera a que /salud reporte el commit pedido (el valor ya fue validado como hexadecimal).
  local i cuerpo
  for ((i = 1; i <= MADY_REINTENTOS; i++)); do
    cuerpo="$(curl -fsS --max-time 5 -H "Host: $MADY_SALUD_HOST" "$MADY_SALUD_URL" 2>/dev/null || true)"
    if [[ "$cuerpo" =~ \"commit\"[[:space:]]*:[[:space:]]*\"$1\" ]]; then
      return 0
    fi
    sleep "$MADY_ESPERA"
  done
  return 1
}

escribir_anterior() {
  # Escritura atómica del registro: mv sobre el mismo directorio.
  printf '%s\n' "$1" > "$ANTERIOR_REG.nuevo"
  mv -Tf "$ANTERIOR_REG.nuevo" "$ANTERIOR_REG"
}

podar() {
  # Conserva los MADY_CONSERVAR releases más nuevos, el activo y el de --revertir.
  local actual protegido nombre_release n=0
  actual="$(basename "$(readlink "$CURRENT")")"
  protegido=""
  if [ -f "$ANTERIOR_REG" ]; then
    protegido="$(cat "$ANTERIOR_REG")"
  fi
  while read -r nombre_release; do
    [[ "$nombre_release" =~ ^[0-9a-f]{40}$ ]] || continue
    n=$((n + 1))
    if [ "$n" -gt "$MADY_CONSERVAR" ] && [ "$nombre_release" != "$actual" ] \
       && [ "$nombre_release" != "$protegido" ]; then
      rm -rf -- "${RELEASES:?}/$nombre_release"
      echo "== borrado release viejo $nombre_release"
    fi
  done < <(find "$RELEASES" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %f\n' | sort -rn | cut -d' ' -f2-)
}

# --- Modo --revertir: vuelve al release registrado como anterior ------------------------------------
if [ "$modo" = "revertir" ]; then
  [ -L "$CURRENT" ] || die "no hay release activo que revertir"
  [ -f "$ANTERIOR_REG" ] || die "no hay registro de release anterior ($ANTERIOR_REG)"
  destino="$(cat "$ANTERIOR_REG")"
  [[ "$destino" =~ ^[0-9a-f]{40}$ ]] || die "el registro de release anterior no es un commit válido"
  [ -d "$RELEASES/$destino" ] || die "el release anterior $destino ya no existe"
  actual="$(basename "$(readlink "$CURRENT")")"
  echo "== revirtiendo de $actual a $destino"
  activar "$destino"
  if reiniciar && verificar_salud "$destino"; then
    escribir_anterior "$actual"
    echo "== revertido a $destino"
    exit 0
  fi
  echo "!! $destino no responde: se vuelve a $actual" >&2
  activar "$actual"
  reiniciar || true
  die "revertir a $destino falló; quedó activo $actual"
fi

# --- Modo instalar: verificación del paquete --------------------------------------------------------
for archivo in "$paquete" "$sumfile"; do
  if [ ! -f "$archivo" ] || [ -L "$archivo" ]; then
    die "falta $(basename "$archivo") en incoming"
  fi
done

esperado=""
nombre_sha=""
read -r esperado nombre_sha < "$sumfile" || true
[[ "$esperado" =~ ^[0-9a-f]{64}$ ]] || die "el .sha256 no tiene un SHA256 válido"
[ "$nombre_sha" = "$nombre" ] || die "el .sha256 no corresponde a $nombre"
obtenido="$(sha256sum "$paquete")"
obtenido="${obtenido%% *}"
[ "$obtenido" = "$esperado" ] || die "el SHA256 no coincide: el paquete no es el esperado"

while IFS= read -r entrada; do
  case "${entrada:0:1}" in
    -|d) ;;
    *) die "el paquete contiene una entrada no permitida (enlace o especial)" ;;
  esac
done < <(tar -tvzf "$paquete")
while IFS= read -r ruta; do
  case "$ruta" in
    /*|../*|*/../*|*/..|..) die "el paquete contiene una ruta insegura" ;;
  esac
done < <(tar -tzf "$paquete")

# --- Extracción en un directorio temporal y promoción del release ------------------------------
tmp="$(mktemp -d "$RELEASES/.tmp-XXXXXXXX")"
trap 'rm -rf "$tmp"' EXIT
tar -xzf "$paquete" -C "$tmp" --no-same-owner
[ "$(cat "$tmp/VERSION" 2>/dev/null || true)" = "$commit" ] \
  || die "el VERSION del paquete no coincide con el commit pedido"

destino="$RELEASES/$commit"
if [ -d "$destino" ]; then
  echo "== release $commit ya presente: se reutiliza"
  rm -rf "$tmp"
else
  mv "$tmp" "$destino"
fi

# Release de root, legible por todos y sin escritura para grupo ni otros: la cuenta del servicio
# (madygraf-app) puede leerlo pero no modificarlo. La app no escribe en disco.
ajustar_permisos() {
  if [ "$(id -u)" -eq 0 ]; then
    chown -R root:root -- "$1"
  fi
  chmod -R u+rwX,go+rX,go-w -- "$1"
  if [ -n "$(find "$1" -perm /022 -print -quit)" ]; then
    die "quedan permisos de escritura para grupo u otros en el release"
  fi
}
ajustar_permisos "$destino"

# --- Venv compartido. pip se fija primero por hash (requirements-pip.txt del release) ----------
req="$destino/requirements.txt"
req_pip="$destino/requirements-pip.txt"
[ -f "$req" ] || die "el paquete no trae requirements.txt"
[ -f "$req_pip" ] || die "el paquete no trae requirements-pip.txt"
if [ ! -x "$VENV/bin/python" ]; then
  echo "== creando venv"
  "$MADY_PYTHON" -m venv "$VENV"
fi
"$VENV/bin/python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' \
  || die "el venv usa Python anterior a 3.12"
"$VENV/bin/python" -m pip install --quiet --disable-pip-version-check \
  --only-binary=:all: --require-hashes -r "$req_pip"
# Dependencias solo si cambian los requisitos. Con --require-hashes: wheels y SHA256 verificados.
huella="$(sha256sum "$req")"
huella="${huella%% *}"
marca="$VENV/.requisitos.sha256"
if [ "$(cat "$marca" 2>/dev/null || true)" != "$huella" ]; then
  echo "== instalando requisitos"
  "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check \
    --only-binary=:all: --require-hashes -r "$req"
  printf '%s' "$huella" > "$marca"
fi

# --- Activación atómica, reinicio y chequeo ------------------------------------------------------
anterior=""
if [ -L "$CURRENT" ]; then
  anterior="$(basename "$(readlink "$CURRENT")")"
fi

echo "== activando $commit"
activar "$commit"
if reiniciar && verificar_salud "$commit"; then
  if [ -n "$anterior" ] && [ "$anterior" != "$commit" ]; then
    escribir_anterior "$anterior"
  fi
  rm -f -- "$paquete" "$sumfile"
  podar
  echo "== despliegue de $commit OK"
  exit 0
fi

echo "!! el chequeo de $commit falló" >&2
if [ -n "$anterior" ] && [ -d "$RELEASES/$anterior" ]; then
  echo "== revirtiendo a $anterior" >&2
  activar "$anterior"
  reiniciar || true
  if verificar_salud "$anterior"; then
    die "despliegue de $commit falló; se revirtió a $anterior"
  fi
  die "despliegue de $commit falló y tampoco responde $anterior: revisar el servicio"
fi
die "despliegue de $commit falló y no hay release anterior al que volver"
