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

if ! compgen -G '/dev/spidev*' >/dev/null; then
  echo "SPI is not enabled. Enable SPI and reboot before running this installer." >&2
  exit 1
fi

if [[ $EUID -eq 0 ]]; then
  echo "Run this as your normal user, not with sudo. The script uses sudo only for apt." >&2
  exit 1
fi

if ! command -v sudo >/dev/null 2>&1; then
  echo "sudo is required to install system packages." >&2
  exit 1
fi

if ! sudo -n true; then
  echo "Passwordless sudo is not working. Aborting" >&2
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

# Run at reboot and at the start of every hour.
REBOOT_LINE="@reboot sleep 60 && cd \"$APP_DIR\" && PYTHONPATH=\"$EPD_LIB\" \"$PYTHON\" \"$APP_DIR/fetchFrame.py\" >> \"$APP_DIR/fetchFrame.log\" 2>&1"
HOURLY_LINE="0 * * * * cd \"$APP_DIR\" && PYTHONPATH=\"$EPD_LIB\" \"$PYTHON\" \"$APP_DIR/fetchFrame.py\" >> \"$APP_DIR/fetchFrame.log\" 2>&1"

# Replace this install's existing entries, rather than adding duplicates.
EXISTING_CRONTAB="$(crontab -l 2>/dev/null || true)"
{
  printf '%s\n' "$EXISTING_CRONTAB" |
    grep -Fv -- "$APP_DIR/fetchFrame.py" || true
  printf '%s\n' "$REBOOT_LINE"
  printf '%s\n' "$HOURLY_LINE"
} | crontab -

# Apply power-saving boot settings only after installation and the first update.
if [[ -f /boot/firmware/config.txt ]]; then
  BOOT_CONFIG=/boot/firmware/config.txt
elif [[ -f /boot/config.txt ]]; then
  BOOT_CONFIG=/boot/config.txt
else
  echo "Unable to find Raspberry Pi boot config at /boot/firmware/config.txt or /boot/config.txt." >&2
  exit 1
fi

sudo "$PYTHON" - "$BOOT_CONFIG" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
start_marker = "# BEGIN avian-visitors power-saving settings"
end_marker = "# END avian-visitors power-saving settings"
lines = path.read_text().splitlines()

if start_marker in lines:
    start = lines.index(start_marker)
    if end_marker not in lines[start + 1:]:
        raise SystemExit(f"Incomplete power-saving settings block in {path}")
    end = lines.index(end_marker, start + 1)
    del lines[start:end + 1]
elif end_marker in lines:
    raise SystemExit(f"Incomplete power-saving settings block in {path}")

while lines and not lines[-1].strip():
    lines.pop()

lines.extend([
    "",
    start_marker,
    "dtparam=act_led_trigger=none",
    "dtoverlay=disable-bt",
    "arm_freq=700",
    end_marker,
])
path.write_text("\n".join(lines) + "\n")
PY

if systemctl cat hciuart.service >/dev/null 2>&1; then
  sudo systemctl disable --now hciuart.service
fi

echo "Power-saving boot settings added to $BOOT_CONFIG. Reboot to apply them."
echo "Wi-Fi and GPIO/SPI remain enabled for networking and the Waveshare display."
