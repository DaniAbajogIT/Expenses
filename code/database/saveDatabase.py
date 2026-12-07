import sqlite3
import os
import uuid
from pathlib import Path


def saveDatabase(connection, path, overwrite=False):
    path = Path(path)
    if path.exists() and not overwrite:
        raise FileExistsError(str(path))
    targetPath = path
    if path.exists():
        targetPath = path.with_name(
            f".{path.name}.{uuid.uuid4().hex}.tmp")
    with targetPath.open("xb"):
        pass
    try:
        target = sqlite3.connect(targetPath)
        try:
            connection.backup(target)
        finally:
            target.close()
        if targetPath != path: os.replace(targetPath, path)
    except (OSError, sqlite3.Error):
        targetPath.unlink(missing_ok=True)
        raise
