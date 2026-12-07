from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules


hiddenImports = collect_submodules("google")
hiddenImports += collect_submodules("google_auth_oauthlib")
hiddenImports += collect_submodules("openpyxl")
hiddenImports += collect_submodules("PIL")
hiddenImports += collect_submodules("pymupdf")
hiddenImports += collect_submodules("docx")
hiddenImports += collect_submodules("reportlab")
hiddenImports += [
    path.stem
    for path in Path(".").glob("*.py")
    if not path.name.startswith("test")
]
for package in ("expenseApplication", "projectTickets", "splitDatabase"):
    hiddenImports += collect_submodules(package)
hiddenImports = list(dict.fromkeys(hiddenImports))

analysis = Analysis(
    ["Expenses.py"],
    pathex=["."],
    binaries=[],
    datas=[("categoryReference.tsv", ".")],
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
