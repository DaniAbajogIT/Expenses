import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path


def useEnvironment():
    if getattr(sys, "frozen", False): return
    if sys.platform != "win32": return

    location = os.environ.get("LOCALAPPDATA")
    if not location: raise SystemExit("LOCALAPPDATA is not set; cannot prepare the Expenses Python environment.")

    environment = Path(location) / "Expenses" / f"venv-py{sys.version_info.major}{sys.version_info.minor}"
    python = environment / "Scripts" / "python.exe"
    if not python.is_file():
        if environment.exists():
            raise SystemExit(f"Cannot use {environment}. Repair it or remove it before starting Expenses again.")
        print(f"Creating the Expenses Python environment in {environment}...", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)

    if Path(sys.executable).resolve() != python.resolve():
        print("Starting with the Expenses Python environment...", flush=True)
        raise SystemExit(subprocess.call([str(python), *sys.argv]))

    projectPath = Path(__file__).resolve().parents[2]
    requirements = projectPath / "config" / "requirements.txt"
    fingerprint = sha256(requirements.read_bytes()).hexdigest()
    fingerprintPath = environment / "requirements.sha256"
    if fingerprintPath.is_file() and fingerprintPath.read_text(encoding="ascii") == fingerprint: return
    print("Checking Expenses dependencies...", flush=True)
    subprocess.run([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(requirements)], check=True)
    fingerprintPath.write_text(fingerprint, encoding="ascii")
