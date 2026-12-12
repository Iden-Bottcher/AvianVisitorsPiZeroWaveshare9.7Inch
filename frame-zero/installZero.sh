
#!/usr/bin/env bash
set -Eeuo pipefail

REPO="https://github.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch.git"
BRANCH="Frame-zero"
SUBDIR="frame-zero"
INSTALL_DIR="${HOME}/avian-visitors-frame-zero"

if [[ $EUID -eq 0 ]]; then
  echo "Run this as your normal user, not with sudo. The script uses sudo only for apt." >&2
  exit 1
fi

if ! command -v sudo >/dev/null 2>&1; then
  echo "sudo is required to install system packages." >&2
  exit 1
fi

sudo apt-get update
sudo apt-get install -y git python3 python3-venv python3-pip

if [[ -e "$INSTALL_DIR" ]]; then
  echo "Install directory already exists: $INSTALL_DIR" >&2
  echo "Move or remove it before running this installer again." >&2
  exit 1
fi

git clone \
  --depth 1 \
  --branch "$BRANCH" \
  --filter=blob:none \
  --sparse \
  "$REPO" "$INSTALL_DIR"

git -C "$INSTALL_DIR" sparse-checkout set "$SUBDIR"

APP_DIR="$INSTALL_DIR/$SUBDIR"
if [[ ! -d "$APP_DIR" ]]; then
  echo "Expected project directory not found: $APP_DIR" >&2
  exit 1
fi

python3 -m venv "$INSTALL_DIR/.venv"
source "$INSTALL_DIR/.venv/bin/activate"
python -m pip install --upgrade pip

installed_manifest=false

if [[ -f "$APP_DIR/requirements.txt" ]]; then
  python -m pip install -r "$APP_DIR/requirements.txt"
  installed_manifest=true
fi

if [[ -f "$APP_DIR/pyproject.toml" || -f "$APP_DIR/setup.py" ]]; then
  python -m pip install -e "$APP_DIR"
  installed_manifest=true
fi

if [[ "$installed_manifest" == false ]]; then
  echo "No requirements.txt, pyproject.toml, or setup.py found."
  echo "The project was checked out, but Python dependencies may need manual installation."
fi

echo
echo "Installed source: $APP_DIR"
echo "Python environment: $INSTALL_DIR/.venv"
echo "Activate it with: source \"$INSTALL_DIR/.venv/bin/activate\""
echo "Check the project README for its launch command and any Raspberry Pi/display setup."
