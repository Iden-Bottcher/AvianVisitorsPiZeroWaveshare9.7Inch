from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


INSTALLER = Path(__file__).with_name("install.sh")


class FrameInstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="frame-installer-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.frame = self.root / "frame"
        self.frame.mkdir()
        self.installer = self.frame / "install.sh"
        self.installer.write_bytes(INSTALLER.read_bytes())
        self.installer.chmod(0o755)
        (self.frame / "shoot.py").write_text("# screenshot entry point\n")
        (self.frame / "requirements-shoot.txt").write_text("playwright==1.62.0\n")

        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "commands.log"
        self.blocked_log = self.root / "blocked-commands.log"
        for command in ("apt", "apt-get", "sudo", "systemctl", "raspi-config", "reboot"):
            executable = self.bin / command
            executable.write_text(
                '#!/bin/sh\n'
                f'printf "%s\\n" "{command}" >> "$BLOCKED_LOG"\n'
                "exit 91\n"
            )
            executable.chmod(0o755)
        python = self.bin / "python3"
        python.write_text("""#!/bin/sh
[ "$1" = -m ] && [ "$2" = venv ] || exit 90
printf "venv %s\\n" "$3" >> "$INSTALL_LOG"
mkdir -p "$3/bin"
cat > "$3/bin/python" <<'CHILD'
#!/bin/sh
printf "%s|%s\\n" "${PLAYWRIGHT_BROWSERS_PATH-}" "$*" >> "$INSTALL_LOG"
[ "${FAIL_ON-}" != "$*" ] || exit 23
CHILD
chmod 755 "$3/bin/python"
""")
        python.chmod(0o755)

    def run_installer(self, **extra_env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(self.installer)],
            cwd=self.root,
            env={
                **os.environ,
                "PATH": f"{self.bin}:{os.environ['PATH']}",
                "INSTALL_LOG": str(self.log),
                "BLOCKED_LOG": str(self.blocked_log),
                **extra_env,
            },
            text=True,
            capture_output=True,
        )

    def test_installs_only_the_shoot_requirements_and_chromium_in_the_frame_venv(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)

        commands = self.log.read_text().splitlines()
        self.assertEqual(commands[0], f"venv {self.frame / '.venv'}")
        self.assertEqual(commands[1], "|-m pip install --upgrade pip")
        self.assertEqual(
            commands[2],
            f"|-m pip install -r {self.frame / 'requirements-shoot.txt'}",
        )
        self.assertEqual(
            commands[3],
            f"{self.frame / '.venv' / 'ms-playwright'}|-m playwright install chromium",
        )
        self.assertTrue((self.frame / "shoot.py").is_file())
        self.assertTrue((self.frame / "requirements-shoot.txt").is_file())
        self.assertFalse(self.blocked_log.exists())

    def test_missing_shoot_script_fails_before_creating_the_venv(self) -> None:
        (self.frame / "shoot.py").unlink()
        result = self.run_installer()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("shoot.py was not found", result.stderr)
        self.assertFalse((self.frame / ".venv").exists())
        self.assertFalse(self.log.exists())

    def test_missing_requirements_file_fails_before_creating_the_venv(self) -> None:
        (self.frame / "requirements-shoot.txt").unlink()
        result = self.run_installer()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requirements-shoot.txt was not found", result.stderr)
        self.assertFalse((self.frame / ".venv").exists())
        self.assertFalse(self.log.exists())

    def test_dependency_install_failure_stops_installation(self) -> None:
        failed_command = f"-m pip install -r {self.frame / 'requirements-shoot.txt'}"
        result = self.run_installer(FAIL_ON=failed_command)

        self.assertEqual(result.returncode, 23)
        commands = self.log.read_text().splitlines()
        self.assertEqual(len(commands), 3)
        self.assertNotIn("playwright install chromium", self.log.read_text())


if __name__ == "__main__":
    unittest.main()
