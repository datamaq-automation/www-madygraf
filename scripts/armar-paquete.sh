#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Arma a mano el paquete del commit actual (equivalente al job `paquete` de ci.yml, pero reproducible).
# Uso: ./scripts/armar-paquete.sh <directorio de salida> [commit esperado de 40 hexadecimales]
# Deja madygraf-<commit>.tar.gz y madygraf-<commit>.tar.gz.sha256 y imprime la línea del .sha256.
set -euo pipefail
umask 022
[ "$#" -ge 1 ] || { echo "uso: $0 <directorio de salida> [commit esperado]" >&2; exit 2; }
salida="$1"
esperado="${2:-}"
[ -d "$salida" ] || { echo "no existe el directorio de salida: $salida" >&2; exit 2; }
[ -z "$(git status --porcelain)" ] || { echo "el árbol no está limpio" >&2; exit 1; }
commit="$(git rev-parse HEAD)"
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo "commit inválido" >&2; exit 1; }
if [ -n "$esperado" ] && [ "$commit" != "$esperado" ]; then
  echo "HEAD es $commit y se esperaba $esperado" >&2
  exit 1
fi
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git archive --format=tar HEAD | tar -xf - -C "$tmp"
printf '%s\n' "$commit" > "$tmp/VERSION"
nombre="madygraf-${commit}.tar.gz"
# Orden, fechas y dueños fijos, y gzip sin nombre ni fecha: el mismo commit da siempre el mismo SHA256.
tar --sort=name --mtime="@$(git show -s --format=%ct HEAD)" --owner=0 --group=0 --numeric-owner \
  -cf - -C "$tmp" . | gzip -n -9 > "$salida/$nombre"
(cd "$salida" && sha256sum "$nombre" > "$nombre.sha256" && cat "$nombre.sha256")
