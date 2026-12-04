#!/usr/bin/env bash
# ============================================================
# start.sh - Lanza la app Streamlit con el mapa interactivo
# ============================================================
# Uso: ./start.sh
# ============================================================

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -x ".venv/bin/python" ]]; then
    echo "No existe .venv. Créalo una vez con:" >&2
    echo "  python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'" >&2
    exit 1
fi

exec .venv/bin/python -m streamlit run app/main.py