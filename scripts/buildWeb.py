import shutil
import tempfile
import zipfile
from pathlib import Path


sourcePath = Path(__file__).resolve().parents[1]
buildPath = Path(tempfile.gettempdir()) / "expenses-web-build"
releasePath = buildPath / "expensesweb"
archivePath = sourcePath / "web" / "webdist" / "expensesweb.zip"


def resetRelease():
    if not releasePath.exists(): return
    shutil.rmtree(releasePath)


def copyWebRelease():
    resetRelease()
    releasePath.mkdir(parents=True)
    for folder in ("code", "lib"):
        shutil.copytree(
            sourcePath / folder, releasePath / folder,
            ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc", "desktop.ini"))
    shutil.copy2(
        sourcePath / "config" / "requirements.txt",
        releasePath / "requirements.txt")
    shutil.copytree(
        sourcePath / "web", releasePath / "web",
        ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", "desktop.ini", "webdist"))
    return releasePath


def main():
    release = copyWebRelease()
    archive = buildPath / "expensesweb.zip"
    with zipfile.ZipFile(
            archive, "w", compression=zipfile.ZIP_DEFLATED) as package:
        for file in release.rglob("*"):
            if file.is_file() and file.name.lower() != "desktop.ini":
                package.write(file, file.relative_to(release).as_posix())
    archivePath.parent.mkdir(parents=True, exist_ok=True)
    temporaryArchive = archivePath.with_suffix(".zip.tmp")
    shutil.copy2(archive, temporaryArchive)
    temporaryArchive.replace(archivePath)
    print(f"Created web package: {archivePath}")
    print("Start it with:")
    print(
        f'py "{release / "web" / "serveWeb.py"}" '
        '--database "C:\\path\\to\\database.sqlite3"')


if __name__ == "__main__":
    main()
