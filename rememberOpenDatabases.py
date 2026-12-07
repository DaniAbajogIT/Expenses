import json
from pathlib import Path

from rememberDatabase import saveSetting, settingsPath


def openDatabasesPath():
    return settingsPath.with_name("openDatabases.json")


def getOpenDatabases():
    path = openDatabasesPath()
    if not path.exists(): return []
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, list): raise ValueError("Invalid saved database tabs.")
    paths = [Path(value) for value in values]
    if any(not path.is_absolute() for path in paths):
        raise ValueError("A saved database tab path is invalid.")
    return paths


def rememberOpenDatabases(paths, activePath=None):
    resolved = []
    for path in paths:
        if not path: continue
        path = str(Path(path).resolve())
        if path not in resolved: resolved.append(path)
    saveSetting(openDatabasesPath(), json.dumps(resolved, ensure_ascii=False))
    if activePath:
        from rememberDatabase import rememberDatabase
        rememberDatabase(activePath)
