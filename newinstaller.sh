#!/usr/bin/env bash

installer_args=()
case "$#" in
  0) ;; 
  1)
    [ "$1" = --educators ] \
      || { echo "Usage: $0 [--educators]" >&2; exit 64; }
    installer_args=(--educators)
    ;;
  *) echo "Usage: $0 [--educators]" >&2; exit 64 ;;
esac

if [ "$EUID" == 0 ]
  then echo "Please run as a non-root user."
  exit
fi

if [ "$(uname -m)" != "aarch64" ] && [ "$(uname -m)" != "x86_64" ];then
  echo "BirdNET-Pi requires a 64-bit OS.
It looks like your operating system is using $(uname -m),
but would need to be aarch64."
  exit 1
fi

PY_VERSION=$(python3 -c "import sys; print(f'{sys.version_info[0]}{sys.version_info[1]}')")
if [ "${PY_VERSION}" == "39" ] ;then
  echo "### BirdNET-Pi requires a newer OS. Bullseye is deprecated, please use Bookworm. ###"
  [ -z "${FORCE_BULLSEYE}" ] && exit
fi

# we require passwordless sudo
sudo -K
if ! sudo -n true; then
    echo "Passwordless sudo is not working. Aborting"
    exit
fi

# Simple new installer
HOME=$HOME
USER=$USER

export HOME=$HOME
export USER=$USER

PACKAGES_MISSING=
for cmd in git jq python3; do
  if ! which $cmd &> /dev/null;then
      PACKAGES_MISSING="${PACKAGES_MISSING} $cmd"
  fi
done
if [[ ! -z $PACKAGES_MISSING ]] ; then
  sudo apt update
  sudo apt -y install $PACKAGES_MISSING
fi

sudo apt update
sudo apt -y install python3-venv

branch=avian-visitors
repository=https://github.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch.git
install_dir="$HOME/BirdNET-Pi"
if [ -e "$install_dir" ] || [ -L "$install_dir" ]; then
  echo "Cannot resume automatically: $install_dir already exists and may contain an older installer that resets detections." >&2
  echo "Do not delete it. Preserve your data and review the existing installation log before choosing a recovery path." >&2
  exit 1
fi
git clone -b "$branch" --depth=1 "$repository" "$install_dir" || exit 1

if "$install_dir/scripts/install_birdnet.sh" "${installer_args[@]}"; then
  frame_dir="$install_dir/frame"
  frame_venv="$frame_dir/.venv"

  echo "Installing the screenshot environment at $frame_venv"
  python3 -m venv "$frame_venv" || exit 1
  "$frame_venv/bin/python" -m pip install --upgrade pip || exit 1
  "$frame_venv/bin/python" -m pip install -r "$frame_dir/requirements-shoot.txt" || exit 1
  "$frame_venv/bin/playwright" install --with-deps chromium || exit 1
 chmod 755 /home/birdmic/BirdNET-Pi/frame/shoot.py



  test -f "$frame_dir/shoot.py" || { echo "frame/shoot.py was not found after installation." >&2; exit 1; }
  echo "Frame screenshot environment installed successfully"

  echo "Installation completed successfully"
  sudo reboot
else
  echo "The installation exited unsuccessfully."
  exit 1
fi
