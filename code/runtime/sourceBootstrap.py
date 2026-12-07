import os
import sys
from importlib.util import spec_from_file_location
from pathlib import Path


class SourceModuleFinder:
    def __init__(self, rootPath, sourcePaths):
        self.rootPath = rootPath
        self.modules = {}
        for sourcePath in sourcePaths:
            with os.scandir(sourcePath) as entries:
                for entry in entries:
                    if entry.is_file() and entry.name.endswith(".py") and entry.name != "__init__.py":
                        self.modules.setdefault(entry.name[:-3], Path(entry.path))
                    elif entry.is_dir() and entry.name != "__pycache__":
                        initializer = Path(entry.path) / "__init__.py"
                        if initializer.is_file(): self.modules.setdefault(entry.name, initializer)

    def find_spec(self, fullname, path=None, target=None):
        if path is not None: return None
        sourcePath = self.modules.get(fullname)
        if sourcePath is not None: return spec_from_file_location(fullname, sourcePath)
        return None


def prepareSourcePaths(projectPath=None):
    rootPath = (
        Path(projectPath)
        if projectPath else Path(__file__).resolve().parents[2])
    if any(isinstance(finder, SourceModuleFinder) and finder.rootPath == rootPath for finder in sys.meta_path): return
    sourcePaths = []
    for sourceRoot in (rootPath / "code", rootPath / "lib"):
        if not sourceRoot.is_dir(): continue
        sourcePaths.append(sourceRoot)
        for sourcePath in sourceRoot.iterdir():
            if sourcePath.name != "__pycache__" and sourcePath.is_dir():
                sourcePaths.append(sourcePath)
    sourcePaths.reverse()
    # Index known source modules once instead of probing every Drive folder per import.
    if sourcePaths: sys.meta_path.insert(0, SourceModuleFinder(rootPath, sourcePaths))
    for sourcePath in sourcePaths:
        if str(sourcePath) not in sys.path: sys.path.append(str(sourcePath))
