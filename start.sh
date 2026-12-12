#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .venv/bin/python ]; then
  python3 -m venv .venv
fi
if [ ! -f .venv/.requirements-installed ] || ! cmp -s requirements.txt .venv/.requirements-installed; then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/.requirements-installed
fi
.venv/bin/python install_launcher.py
export PATH="$(pwd)/.venv/bin:$PATH"
exec .venv/bin/python run.py
