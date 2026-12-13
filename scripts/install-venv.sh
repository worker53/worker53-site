#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHON_VERSION="${PYTHON_VERSION:-3.12}"

export PATH="${HOME}/.local/bin:${PATH}"

rm -rf .venv

if command -v uv >/dev/null 2>&1; then
  uv python install "$PYTHON_VERSION"
  uv venv --python "$PYTHON_VERSION" .venv
  echo "venv ready (uv, Python $PYTHON_VERSION, stdlib only) at $ROOT/.venv"
  exit 0
fi

python3 -m venv .venv
echo "venv ready at $ROOT/.venv ($(.venv/bin/python -V))"