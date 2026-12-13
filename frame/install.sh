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

echo "Installing Chromium system dependencies"
if [ "$(id -u)" -eq 0 ]; then
  "$VENV/bin/python" -m playwright install-deps chromium
elif command -v sudo >/dev/null 2>&1; then
  sudo "$VENV/bin/python" -m playwright install-deps chromium
else
  echo "Root privileges are required to install Chromium system dependencies; run this script as root or install them manually." >&2
  exit 1
fi

PLAYWRIGHT_BROWSERS_PATH="$VENV/ms-playwright" \
  "$VENV/bin/python" -m playwright install chromium

echo "Screenshot environment installed successfully"
