#!/usr/bin/env bash
set -Eeuo pipefail

REPO="https://github.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch.git"
BRANCH="avian-visitors"
SUBDIR="frame-zero"
INSTALL_DIR="${HOME}/avian-visitors-frame-zero"

WAVESHARE_REPO="https://github.com/waveshareteam/9.7inch_e-Paper_E.git"
WAVESHARE_BRANCH="main"
WAVESHARE_SUBDIR="example/RaspberryPi_JetsonNano/python/lib"

PYTHON="/usr/bin/python3"

if [[ $EUID -eq 0 ]]; then
  echo "Run this as your normal user, not with sudo. The script uses sudo only for apt." >&2
  exit 1
fi

if ! command -v sudo >/dev/null 2>&1; then
  echo "sudo is required to install system packages." >&2
  exit 1
fi

if [[ -e "$INSTALL_DIR" ]]; then
  echo "Install directory already exists: $INSTALL_DIR" >&2
  echo "Move or remove it before running this installer again." >&2
  exit 1
fi

sudo apt-get update
sudo apt-get install -y \
  git \
  python3 \
  python3-pip \
  python3-pil \
  python3-spidev \
  python3-rpi.gpio \
  rfkill

# Check out the application.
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

# Check out the Waveshare Python driver into vendor/.
WAVESHARE_DIR="$INSTALL_DIR/vendor/9.7inch_e-Paper_E"

git clone \
  --depth 1 \
  --branch "$WAVESHARE_BRANCH" \
  --filter=blob:none \
  --sparse \
  "$WAVESHARE_REPO" "$WAVESHARE_DIR"

git -C "$WAVESHARE_DIR" sparse-checkout set "$WAVESHARE_SUBDIR"

EPD_LIB="$WAVESHARE_DIR/$WAVESHARE_SUBDIR"

if [[ ! -f "$EPD_LIB/waveshare_epd/epd9in7e.py" ]]; then
  echo "Expected Waveshare driver not found under: $EPD_LIB" >&2
  exit 1
fi

# Make `from waveshare_epd import epd9in7e` work for ordinary python3 runs
# by adding the vendor library directory to this user's Python search path.
USER_SITE="$("$PYTHON" -c 'import site; print(site.getusersitepackages())')"
mkdir -p "$USER_SITE"
printf '%s\n' "$EPD_LIB" > "$USER_SITE/waveshare_epd_vendor.pth"

# Install project-specific dependencies without creating a venv.
# --user keeps pip-installed packages in this user's account.
PIP_ARGS=(--user --break-system-packages)

if [[ -f "$APP_DIR/requirements.txt" ]]; then
  "$PYTHON" -m pip install "${PIP_ARGS[@]}" -r "$APP_DIR/requirements.txt"
fi

if [[ -f "$APP_DIR/pyproject.toml" || -f "$APP_DIR/setup.py" ]]; then
  "$PYTHON" -m pip install "${PIP_ARGS[@]}" -e "$APP_DIR"
fi

echo
echo "Installed application: $APP_DIR"
echo "Installed Waveshare driver: $EPD_LIB"
echo "Python: $PYTHON"

# Run once as soon as installation finishes.
cd "$APP_DIR"
PYTHONPATH="$EPD_LIB${PYTHONPATH:+:$PYTHONPATH}" \
  "$PYTHON" "$APP_DIR/fetchFrame.py" >> "$APP_DIR/fetchFrame.log" 2>&1

# Remove this install's legacy cron entries to avoid duplicate runs.
if command -v crontab >/dev/null 2>&1; then
  EXISTING_CRONTAB="$(crontab -l 2>/dev/null || true)"
  {
    printf '%s\n' "$EXISTING_CRONTAB" |
      grep -Fv -- "$APP_DIR/fetchFrame.py" || true
  } | crontab -
fi

# Run once at the start of every hour. The systemd service runs as this user
# so it can access the user's Python packages and the application files.
SERVICE_USER="$(id -un)"
sudo tee /etc/systemd/system/avian-frame-fetch.service >/dev/null <<EOF
[Unit]
Description=Fetch and display the latest AvianVisitors frame

[Service]
Type=oneshot
User=$SERVICE_USER
WorkingDirectory=$APP_DIR
Environment="PYTHONPATH=$EPD_LIB"
ExecStart=$PYTHON $APP_DIR/wakeRunOff.py
StandardOutput=append:$APP_DIR/fetchFrame.log
StandardError=append:$APP_DIR/fetchFrame.log
TimeoutStartSec=10min
EOF

sudo tee /etc/systemd/system/avian-frame-fetch.timer >/dev/null <<'EOF'
[Unit]
Description=Fetch the AvianVisitors frame hourly

[Timer]
OnCalendar=hourly
Persistent=true
Unit=avian-frame-fetch.service

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now avian-frame-fetch.timer
