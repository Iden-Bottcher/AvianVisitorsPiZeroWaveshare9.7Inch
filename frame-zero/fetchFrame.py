#!/usr/bin/env python3
# Fetch frame.png from http://192.168.8.202/frame.png, if the server is serving a newer version. After fetching frame.png, it will validate the download before overwriting the old image. 
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
import os
import subprocess
import sys

URL = "http://192.168.8.202/frame.png"
SCRIPT_DIR = Path(__file__).resolve().parent
DEST = SCRIPT_DIR / "frame.png"
TEMP = SCRIPT_DIR / "frameTemp.png"
DISPLAY = SCRIPT_DIR / "display.py"
TIMEOUT = 15


def main():
    try:
        # Read the server's timestamp without downloading the image.
        request = Request(URL, method="HEAD")
        with urlopen(request, timeout=TIMEOUT) as response:
            last_modified = response.headers.get("Last-Modified")

        server_time = None
        if last_modified:
            server_time = parsedate_to_datetime(last_modified)
            if server_time.tzinfo is None:
                server_time = server_time.replace(tzinfo=timezone.utc)
            server_timestamp = server_time.timestamp()

        # If the local copy exists, download only when the server timestamp is newer.
        if DEST.exists():
            if server_time is None:
                print("Server did not provide Last-Modified; cannot compare timestamps.")
                return

            if server_timestamp <= DEST.stat().st_mtime:
                print("Local frame.png is up to date.")
                return

        # Download to a temporary file so the existing image remains untouched.
        with urlopen(URL, timeout=TIMEOUT) as response:
            TEMP.write_bytes(response.read())

        # Check that the downloaded file is a readable PNG before replacing the local copy.
        from PIL import Image

        with Image.open(TEMP) as image:
            if image.format != "PNG":
                raise ValueError("Downloaded file is not a PNG.")
            image.verify()

        # Keep the server timestamp locally for the next comparison.
        if server_time is not None:
            os.utime(TEMP, (server_timestamp, server_timestamp))

        # Replace the old file only after the new one passes validation.
        os.replace(TEMP, DEST)
        print("Updated frame.png.")
        subprocess.run(
            [sys.executable, str(DISPLAY), str(DEST)],
            check=True,
        )

    except Exception as error:
        print(f"Update failed: {error}")
    finally:
        # Remove the temporary file if an error occurred before replacement.
        TEMP.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

