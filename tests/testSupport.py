import sys
from pathlib import Path

projectPath = Path(__file__).resolve().parents[1]
if str(projectPath) not in sys.path: sys.path.insert(0, str(projectPath))

from sourceBootstrap import prepareSourcePaths

prepareSourcePaths(projectPath)
