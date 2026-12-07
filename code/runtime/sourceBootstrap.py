import sys
from pathlib import Path


def prepareSourcePaths(projectPath=None):
    rootPath = (
        Path(projectPath)
        if projectPath else Path(__file__).resolve().parents[2])
    for sourceRoot in (rootPath / "code", rootPath / "lib"):
        if not sourceRoot.is_dir(): continue
        if str(sourceRoot) not in sys.path: sys.path.insert(0, str(sourceRoot))
        for sourcePath in sourceRoot.iterdir():
            if sourcePath.is_dir() and str(sourcePath) not in sys.path:
                sys.path.insert(0, str(sourcePath))
