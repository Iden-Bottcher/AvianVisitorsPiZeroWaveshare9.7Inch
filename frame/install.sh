#!/usr/bin/env bash
set -euo pipefail

FRAME=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd -P)
FRAME_PARENT=$(dirname -- "$FRAME")
FRAME_NAME=$(basename -- "$FRAME")

if [ "$FRAME_NAME" != "frame" ]; then
  echo "frame/install.sh: expected to run from a directory named frame." >&2
  exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
  echo "frame/install.sh: curl is required to download the frame directory." >&2
  exit 1
fi
if ! command -v tar >/dev/null 2>&1; then
  echo "frame/install.sh: tar is required to extract the frame directory." >&2
  exit 1
fi

SOURCE_URL="https://github.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch/archive/refs/heads/avian-visitors.tar.gz"
STAGING=$(mktemp -d "$FRAME_PARENT/.frame-install.XXXXXX")
cleanup() {
  rm -rf -- "$STAGING"
}
trap cleanup EXIT

mkdir -p "$STAGING/extracted"
echo "Downloading frame directory from the avian-visitors branch"
curl -fL --retry 3 "$SOURCE_URL" -o "$STAGING/source.tar.gz"
tar -xzf "$STAGING/source.tar.gz" -C "$STAGING/extracted" --strip-components=1

NEW_FRAME="$STAGING/extracted/frame"
if [ ! -d "$NEW_FRAME" ] || [ ! -f "$NEW_FRAME/install.sh" ] || \
   [ ! -f "$NEW_FRAME/shoot.py" ] || [ ! -f "$NEW_FRAME/requirements-shoot.txt" ]; then
  echo "frame/install.sh: downloaded frame directory is incomplete." >&2
  exit 1
fi
if [ -L "$FRAME" ]; then
  echo "frame/install.sh: refusing to replace a symbolic link at $FRAME." >&2
  exit 1
fi

BACKUP="$STAGING/old-frame"
if [ -e "$FRAME" ]; then
  mv -- "$FRAME" "$BACKUP"
fi
if ! mv -- "$NEW_FRAME" "$FRAME"; then
  if [ -e "$BACKUP" ] && ! mv -- "$BACKUP" "$FRAME"; then
    trap - EXIT
    echo "frame/install.sh: replacement failed; the original frame directory remains at $BACKUP." >&2
    exit 1
  fi
  echo "frame/install.sh: could not install the downloaded frame directory." >&2
  exit 1
fi

echo "Frame directory replaced successfully"

VENV="$FRAME/.venv"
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
