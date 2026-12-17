#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# CI local de www-madygraf (SPEC 06). Único punto de entrada: linter (si está configurado) y tests.
# Sale con 0 solo si todo pasa. No usa red, no toca el VPS y no escribe en el repo.
set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$raiz"

if [[ -x ./venv/bin/python ]]; then
  python=./venv/bin/python
else
  python=python3
fi

# No generar __pycache__ ni .pytest_cache: el CI no debe cambiar el árbol de trabajo.
export PYTHONDONTWRITEBYTECODE=1

if [[ -f ruff.toml || -f .ruff.toml ]] || grep -qs '^\[tool\.ruff' pyproject.toml; then
  echo "== ruff check"
  "$python" -m ruff check --no-cache .
else
  echo "== ruff: no configurado en el proyecto, se omite"
fi

echo "== pytest"
"$python" -m pytest -q -p no:cacheprovider
echo "== CI local OK"
