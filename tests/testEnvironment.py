from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from useEnvironment import useEnvironment
from sourceBootstrap import prepareSourcePaths


class TestEnvironment(unittest.TestCase):
    def testSourcePathsKeepLibraryPrecedenceWithoutCacheFolders(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for parts in (("code",), ("lib",), ("code", "application"), ("code", "__pycache__")):
                root.joinpath(*parts).mkdir(parents=True, exist_ok=True)
            for source in (root / "lib", root / "code" / "application"):
                (source / "readFixture.py").touch()
            with patch("sourceBootstrap.sys.path", ["pythonLibraries"]), patch("sourceBootstrap.sys.meta_path", list(sys.meta_path)):
                prepareSourcePaths(root)
                paths = list(sys.path)
                prepareSourcePaths(root)
                self.assertEqual(sys.path, paths)
                self.assertEqual(paths[0], "pythonLibraries")
                self.assertLess(paths.index(str(root / "lib")), paths.index(str(root / "code")))
                self.assertIn(str(root / "code" / "application"), paths)
                self.assertNotIn(str(root / "code" / "__pycache__"), paths)
                finder = next(finder for finder in sys.meta_path if getattr(finder, "rootPath", None) == root)
                self.assertEqual(finder.find_spec("readFixture").origin, str(root / "lib" / "readFixture.py"))
                self.assertIsNone(finder.find_spec("readFixture", ["packagePath"]))
                self.assertIsNone(finder.find_spec("missingFixture"))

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
            requirements = Path(folder) / "config" / "requirements.txt"
            requirements.parent.mkdir()
            requirements.write_text("openpyxl>=3.1\n", encoding="utf-8")
            with (patch("useEnvironment.__file__", str(source)), patch("useEnvironment.sys.platform", "win32"),
                  patch("useEnvironment.sys.executable", str(python)), patch.dict("os.environ", {"LOCALAPPDATA": folder}),
                  patch("useEnvironment.subprocess.run") as run, patch("useEnvironment.subprocess.call") as execute):
                useEnvironment()
                run.assert_called_once_with([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(requirements.resolve())], check=True)
                run.reset_mock()
                useEnvironment()
                run.assert_not_called()
                requirements.write_text("openpyxl>=3.2\n", encoding="utf-8")
                run.side_effect = subprocess.CalledProcessError(1, "pip")
                with self.assertRaises(subprocess.CalledProcessError): useEnvironment()
                run.reset_mock(side_effect=True)
                useEnvironment()
                run.assert_called_once()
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
