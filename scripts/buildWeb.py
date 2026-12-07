import shutil
import zipfile
from pathlib import Path


sourcePath = Path(__file__).resolve().parents[1]
releasePath = sourcePath / "web" / "webdist" / "expensesweb"


def copyWebRelease():
    if releasePath.exists():
        shutil.rmtree(releasePath)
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
    archive = release.parent / "expensesweb.zip"
    with zipfile.ZipFile(
            archive, "w", compression=zipfile.ZIP_DEFLATED) as package:
        for file in release.rglob("*"):
            if file.is_file() and file.name.lower() != "desktop.ini":
                package.write(file, file.relative_to(release).as_posix())
    print(f"Created web package: {archive}")
    print("Start it with:")
    print(
        f'py "{release / "web" / "serveWeb.py"}" '
        '--database "C:\\path\\to\\database.sqlite3"')


if __name__ == "__main__":
    main()
