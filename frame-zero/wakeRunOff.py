#!/usr/bin/env python3

from pathlib import Path
import subprocess
import sys
import time

SCRIPT_DIR = Path(__file__).resolve().parent
FETCH_FRAME = SCRIPT_DIR / "fetchFrame.py"


def set_wifi(state):
    subprocess.run(["sudo", "rfkill", state, "wifi"], check=True)


def main():
    try:
        set_wifi("unblock")
        time.sleep(20)
        subprocess.run(
            [sys.executable, str(FETCH_FRAME)],
            cwd=SCRIPT_DIR,
            check=True,
        )
    finally:
        set_wifi("block")


if __name__ == "__main__":
    main()
