#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[mcp,analysis,organic,test]'
.venv/bin/python -m pytest -q
.venv/bin/bland-forge plan examples/jeep.json
printf '\nInstall complete. Install Blender separately; run a real build before claiming readiness.\n'
