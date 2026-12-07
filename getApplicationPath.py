import os
import sys
from pathlib import Path


def getApplicationPath():
    if location := os.environ.get("LOCALAPPDATA"):
        return Path(location) / "Expenses"
    if location := os.environ.get("XDG_CONFIG_HOME"):
        return Path(location) / "Expenses"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Expenses"
    return Path.home() / ".config" / "Expenses"
