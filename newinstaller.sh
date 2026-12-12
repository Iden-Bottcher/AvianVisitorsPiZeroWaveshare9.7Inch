#!/usr/bin/env bash

if [ "$#" -ne 0 ]; then
  echo "Usage: $0" >&2
  exit 64
fi

if [ "$EUID" -eq 0 ]; then
  echo "Please run as a non-root user." >&2
  exit 1
fi

case "$(uname -m)" in
  aarch64|x86_64) ;;
  *)
    echo "The screenshot environment requires a 64-bit OS; found $(uname -m)." >&2
    exit 1
    ;;
esac

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required." >&2
  exit 1
fi

if ! command -v sudo >/dev/null 2>&1 || ! sudo -n true; then
  echo "Passwordless sudo is required to install Python and Chromium system dependencies." >&2
  exit 1
fi

sudo apt-get update || exit 1
sudo apt-get install -y python3-venv || exit 1

branch=avian-visitors
raw_url="https://raw.githubusercontent.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch/$branch/frame"
frame_dir="$HOME/BirdNET-Pi/frame"
frame_venv="$frame_dir/.venv"

mkdir -p "$frame_dir" || exit 1

python3 - "$raw_url" "$frame_dir" <<'PY' || exit 1
from pathlib import Path
import sys
from urllib.request import urlopen

base_url, destination = sys.argv[1:]
destination = Path(destination)
for filename in ("shoot.py", "requirements-shoot.txt"):
    with urlopen(f"{base_url}/{filename}", timeout=30) as response:
        (destination / filename).write_bytes(response.read())
PY

 echo "Installing the screenshot environment at $frame_venv"
python3 -m venv "$frame_venv" || exit 1
"$frame_venv/bin/python" -m pip install --upgrade pip || exit 1
"$frame_venv/bin/python" -m pip install -r "$frame_dir/requirements-shoot.txt" || exit 1
"$frame_venv/bin/playwright" install --with-deps chromium || exit 1

test -f "$frame_dir/shoot.py" || { echo "frame/shoot.py was not downloaded." >&2; exit 1; }
echo "Frame screenshot environment installed successfully"
