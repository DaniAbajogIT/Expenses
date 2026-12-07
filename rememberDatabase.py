import tempfile
import json
from pathlib import Path

from getApplicationPath import getApplicationPath


settingsPath = getApplicationPath() / "activeDatabase.txt"


def saveSetting(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(value)
        temporary.replace(path)
    finally:
        if temporary is not None: temporary.unlink(missing_ok=True)


def rememberDatabase(path):
    saveSetting(settingsPath, str(Path(path).resolve()))


def rememberWindowGeometry(state, geometry):
    saveSetting(
        settingsPath.with_name("windowGeometry.json"),
        json.dumps({"state": state, "geometry": geometry}))


def getWindowGeometry():
    path = settingsPath.with_name("windowGeometry.json")
    if not path.exists(): return None
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("geometry"), str):
        raise ValueError("The saved window geometry is invalid.")
    if value.get("state") not in ("normal", "zoomed", "iconic", "withdrawn"):
        raise ValueError("The saved window state is invalid.")
    return value
