from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules


projectPath = Path(SPECPATH).resolve().parent
sourceRoots = [projectPath / "code", projectPath / "lib"]
sourceFiles = [
    path
    for root in sourceRoots
    for path in root.rglob("*.py")
    if path.name not in ("Expenses.py", "__init__.py")
]
sourcePaths = [projectPath, *sourceRoots]
sourcePaths += [path.parent for path in sourceFiles]
sourcePaths = list(dict.fromkeys(str(path) for path in sourcePaths))

hiddenImports = collect_submodules("google")
hiddenImports += collect_submodules("google_auth_oauthlib")
hiddenImports += collect_submodules("openpyxl")
hiddenImports += collect_submodules("PIL")
hiddenImports += collect_submodules("pymupdf")
hiddenImports += collect_submodules("docx")
hiddenImports += collect_submodules("reportlab")
hiddenImports += [path.stem for path in sourceFiles]
for package in ("expenseApplication", "projectTickets", "splitDatabase"):
    hiddenImports += collect_submodules(package)
hiddenImports = list(dict.fromkeys(hiddenImports))

analysis = Analysis(
    [str(projectPath / "Expenses.py")],
    pathex=sourcePaths,
    binaries=[],
    datas=[(
        str(projectPath / "lib" / "data" / "categoryReference.tsv"),
        "lib/data")],
    hiddenimports=hiddenImports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=2,
)

pyz = PYZ(analysis.pure)
executable = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="Expenses",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
