from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

import pytest


ROOT = Path(__file__).resolve().parents[1]
PHP = shutil.which("php")


@pytest.fixture
def capture_server():
    if not PHP or not shutil.which("flock") or not shutil.which("nohup"):
        pytest.skip("PHP and process-lock tools are required")

    temp = Path(tempfile.mkdtemp(prefix="avian-frame-capture-"))
    webroot = temp / "www"
    for path in [
        "avian/api/frame-capture.php",
        "avian/api/admin-auth.php",
        "avian/api/admin-state.php",
        "avian/api/educator-state.php",
    ]:
        target = webroot / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / path, target)

    frame = webroot / "frame"
    python = frame / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    (frame / ".venv/ms-playwright").mkdir(parents=True)
    python.write_text(
        "#!/bin/sh\n"
        'printf "%s\\n" "__INVOCATION__" >> "$AVIAN_FRAME_CAPTURE_TEST_LOG"\n'
        'printf "%s\\n" "$@" >> "$AVIAN_FRAME_CAPTURE_TEST_LOG"\n'
        'while [ "$#" -gt 0 ]; do if [ "$1" = "--out" ]; then shift; printf "png-data" >"$1"; break; fi; shift; done\n'
        "sleep 0.2\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    (frame / "shoot.py").write_text("# test shooter\n", encoding="utf-8")
    direct_local = temp / "direct-local.php"
    direct_local.write_text(
        "<?php\n"
        "if (isset($_SERVER['HTTP_X_TEST_REMOTE'])) {\n"
        "  $_SERVER['AVIAN_DIRECT_LOCAL'] = '0';\n"
        "  $_SERVER['AVIAN_FORCE_AUTH'] = '1';\n"
        "} else {\n"
        "  $_SERVER['AVIAN_DIRECT_LOCAL'] = '1';\n"
        "  $_SERVER['AVIAN_FORCE_AUTH'] = '0';\n"
        "}\n",
        encoding="utf-8",
    )
    direct_local.write_text(
        direct_local.read_text(encoding="utf-8")
        + "$_SERVER['AVIAN_EXTRACTED_ROOT'] = getenv('AVIAN_FRAME_CAPTURE_WEBROOT');\n",
        encoding="utf-8",
    )

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = os.environ.copy()
    env["AVIAN_FRAME_CAPTURE_STATE_DIR"] = str(temp / "state")
    env["AVIAN_FRAME_CAPTURE_TEST_LOG"] = str(temp / "python-args.log")
    env["AVIAN_FRAME_CAPTURE_WEBROOT"] = str(webroot)
    server = subprocess.Popen(
        [PHP, "-d", f"auto_prepend_file={direct_local}", "-S", f"127.0.0.1:{port}", "-t", str(webroot)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    base = f"http://127.0.0.1:{port}"

    def request(body=None, *, method="POST", origin=None, extra_headers=None):
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if origin is not None:
            headers["Origin"] = origin
        elif method == "POST":
            headers["Origin"] = base
        headers.update(extra_headers or {})
        req = urllib.request.Request(
            base + "/avian/api/frame-capture.php",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    for _ in range(50):
        try:
            request(method="GET")
            break
        except OSError:
            time.sleep(0.05)
    else:
        server.terminate()
        server.wait(timeout=3)
        shutil.rmtree(temp)
        pytest.fail("PHP test server did not start")

    yield temp, base, request

    server.terminate()
    try:
        server.wait(timeout=3)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=3)
    shutil.rmtree(temp)


def _payload(species=None, hours=24):
    return {
        "hours": hours,
        "species": species if species is not None else [
            {"sci": "Corvus brachyrhynchos", "com": "American Crow", "n": 2}
        ],
    }


def test_trigger_requires_same_origin_post_and_valid_payload(capture_server):
    _temp, base, request = capture_server
    assert request(method="GET")[0] == 405
    assert request(_payload(), origin="https://attacker.example")[0] == 403
    assert request(_payload(), origin=base + ":1")[0] == 403
    assert request(_payload(), extra_headers={"X-Test-Remote": "1"})[0] == 401
    assert request({"hours": 0, "species": []})[0] == 400
    assert request(_payload([{"sci": "Crow", "com": "Crow", "n": -1}]))[0] == 400


def test_trigger_deduplicates_and_serializes_capture_runs(capture_server):
    temp, _base, request = capture_server
    first_payload = _payload([
        {"sci": "Corvus brachyrhynchos", "com": "American Crow", "n": 2},
        {"sci": "Turdus migratorius", "com": "American Robin", "n": 1},
    ])
    assert request(first_payload)[0] == 202
    reordered = _payload(list(reversed(first_payload["species"])))
    assert request(reordered)[0] == 202
    assert json.loads(request(reordered)[1])["duplicate"] is True

    changed = _payload([{"sci": "Turdus migratorius", "com": "American Robin", "n": 1}])
    assert request(changed)[0] == 429
    time.sleep(5.1)
    capture_lock = temp / "state/capture.lock"
    with capture_lock.open("a") as held_lock:
        fcntl.flock(held_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert request(changed)[0] == 409
        fcntl.flock(held_lock, fcntl.LOCK_UN)
    assert request(changed)[0] == 202

    args_path = temp / "python-args.log"
    deadline = time.monotonic() + 2
    while not args_path.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    time.sleep(0.3)
    lines = args_path.read_text(encoding="utf-8").splitlines()
    first_invocation = lines.index("__INVOCATION__")
    next_run = (
        lines.index("__INVOCATION__", first_invocation + 1)
        if "__INVOCATION__" in lines[first_invocation + 1:]
        else len(lines)
    )
    args = lines[first_invocation + 1:next_run]
    assert args[0] == str(temp / "www/frame/shoot.py")
    assert args[1:3] == ["--url", _base]
    assert args[3] == "--out"
    assert args[4].startswith(str(temp / "www/.frame-capture-"))
    assert args[4].endswith(".png")
    assert args[5:] == ["--window-hours", "24"]
    published = temp / "www/frame.png"
    assert published.read_bytes() == b"png-data"
    assert published.stat().st_mode & 0o777 == 0o644
    assert not Path(args[4]).exists()
