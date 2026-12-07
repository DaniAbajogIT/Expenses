from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from useEnvironment import useEnvironment


class TestEnvironment(unittest.TestCase):
    def testUseFrozenDependencies(self):
        with patch("useEnvironment.sys.frozen", True, create=True), patch("useEnvironment.subprocess.run") as run:
            useEnvironment()
        run.assert_not_called()

    def testCreateLocalEnvironment(self):
        with tempfile.TemporaryDirectory() as folder:
            environment = Path(folder) / "Expenses" / f"venv-py{sys.version_info.major}{sys.version_info.minor}"
            python = environment / "Scripts" / "python.exe"
            with (patch("useEnvironment.sys.platform", "win32"), patch.dict("os.environ", {"LOCALAPPDATA": folder}),
                  patch("useEnvironment.subprocess.run") as run, patch("useEnvironment.subprocess.call", return_value=0) as execute):
                with self.assertRaises(SystemExit):
                    useEnvironment()
            run.assert_called_once_with([sys.executable, "-m", "venv", str(environment)], check=True)
            self.assertEqual(execute.call_args.args[0][0], str(python))

    def testCheckRequirementsInLocalEnvironment(self):
        with tempfile.TemporaryDirectory() as folder:
            environment = Path(folder) / "Expenses" / f"venv-py{sys.version_info.major}{sys.version_info.minor}"
            python = environment / "Scripts" / "python.exe"
            python.parent.mkdir(parents=True)
            python.touch()
            source = Path(folder) / "code" / "runtime" / "useEnvironment.py"
            with (patch("useEnvironment.__file__", str(source)), patch("useEnvironment.sys.platform", "win32"),
                  patch("useEnvironment.sys.executable", str(python)), patch.dict("os.environ", {"LOCALAPPDATA": folder}),
                  patch("useEnvironment.subprocess.run") as run, patch("useEnvironment.subprocess.call") as execute):
                useEnvironment()
            run.assert_called_once_with([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(Path(folder).resolve() / "config" / "requirements.txt")], check=True)
            execute.assert_not_called()

    def testStopWhenDependencyInstallationFails(self):
        with tempfile.TemporaryDirectory() as folder:
            environment = Path(folder) / "Expenses" / f"venv-py{sys.version_info.major}{sys.version_info.minor}"
            python = environment / "Scripts" / "python.exe"
            python.parent.mkdir(parents=True)
            python.touch()
            with (patch("useEnvironment.sys.platform", "win32"), patch("useEnvironment.sys.executable", str(python)),
                  patch.dict("os.environ", {"LOCALAPPDATA": folder}), patch("useEnvironment.subprocess.run", side_effect=subprocess.CalledProcessError(1, "pip"))):
                with self.assertRaises(subprocess.CalledProcessError):
                    useEnvironment()

    def testDoNotOverwriteBrokenLocalEnvironment(self):
        with tempfile.TemporaryDirectory() as folder:
            environment = Path(folder) / "Expenses" / f"venv-py{sys.version_info.major}{sys.version_info.minor}"
            environment.mkdir(parents=True)
            with (patch("useEnvironment.sys.platform", "win32"), patch.dict("os.environ", {"LOCALAPPDATA": folder}),
                  patch("useEnvironment.subprocess.run") as run):
                with self.assertRaisesRegex(SystemExit, "Repair it or remove it"):
                    useEnvironment()
            run.assert_not_called()


if __name__ == "__main__":
    if "--probe" in sys.argv:
        useEnvironment()
        import google.auth
        import google_auth_oauthlib
        print(f"Dependencies available: {sys.executable}")
    else:
        unittest.main()
