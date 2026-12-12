#!/usr/bin/env bash
set -euo pipefail

FRAME=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd -P)
VENV="$FRAME/.venv"

if [ ! -f "$FRAME/shoot.py" ]; then
  echo "frame/install.sh: shoot.py was not found." >&2
  exit 1
fi
if [ ! -f "$FRAME/requirements-shoot.txt" ]; then
  echo "frame/install.sh: requirements-shoot.txt was not found." >&2
  exit 1
fi

echo "Creating the screenshot environment at $VENV"
python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install -r "$FRAME/requirements-shoot.txt"
PLAYWRIGHT_BROWSERS_PATH="$VENV/ms-playwright" \
  "$VENV/bin/python" -m playwright install chromium

echo "Screenshot environment installed successfully"
