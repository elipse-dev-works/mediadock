import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import install_launcher


@unittest.skipIf(os.name == "nt", "Unix launcher test")
class LauncherTests(unittest.TestCase):
    def test_installed_command_dispatches_cli_from_other_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            launcher = install_launcher.install_launcher(Path(folder) / "bin")
            result = subprocess.run([str(launcher), "--cli", "--help"], cwd=folder,
                                    capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("mediadock --cli", result.stdout)

    def test_command_uses_existing_venv_from_any_working_directory(self):
        with tempfile.TemporaryDirectory(prefix="media dock ") as temp:
            root = Path(temp) / "project with spaces"
            python = root / ".venv" / "bin" / "python"
            python.parent.mkdir(parents=True)
            python.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
            python.chmod(0o755)
            (root / "run.py").write_text("", encoding="utf-8")
            with patch.object(install_launcher, "ROOT", root):
                launcher = install_launcher.install_launcher(Path(temp) / "user bin")
            result = subprocess.run([str(launcher), "--example"], cwd=temp,
                                    capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.splitlines(), [str(root / "run.py"), "--example"])


if __name__ == "__main__":
    unittest.main()
