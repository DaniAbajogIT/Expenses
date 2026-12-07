from pathlib import Path

from rememberDatabase import settingsPath


def getLastDatabase():
    if not settingsPath.exists(): return None
    text = settingsPath.read_text(encoding="utf-8").strip()
    if not text or not Path(text).is_absolute():
        raise ValueError("The saved database path is invalid.")
    return Path(text)
