#!/usr/bin/env bash
# Game QA Report Generator launcher for macOS and Linux.
set -e
cd "$(dirname "$0")"

PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
  echo "Python 3.8 or newer is required: https://www.python.org/downloads/"
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Creating a private Python environment in .venv ..."
  "$PY" -m venv .venv
fi

if [ ! -f ".venv/.installed" ]; then
  echo "Installing requirements. This happens once ..."
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/.installed
fi

exec .venv/bin/python main.py serve "$@"
