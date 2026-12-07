import shutil
from pathlib import Path


sourcePath = Path(__file__).resolve().parent
releasePath = sourcePath / "distWeb" / "ExpensesWeb"


def copyWebRelease():
    if releasePath.exists():
        shutil.rmtree(releasePath)
    releasePath.mkdir(parents=True)
    for file in sourcePath.iterdir():
        if file.suffix == ".py" and not file.name.startswith("test"):
            shutil.copy2(file, releasePath / file.name)
    for package in ("expenseApplication", "projectTickets", "splitDatabase"):
        shutil.copytree(
            sourcePath / package, releasePath / package,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy2(
        sourcePath / "categoryReference.tsv",
        releasePath / "categoryReference.tsv")
    shutil.copy2(
        sourcePath / "requirements.txt",
        releasePath / "requirements.txt")
    shutil.copytree(
        sourcePath / "web", releasePath / "web",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return releasePath


def main():
    release = copyWebRelease()
    archive = shutil.make_archive(
        str(release.parent / "ExpensesWeb"), "zip", release)
    print(f"Created web package: {archive}")
    print("Start it with:")
    print(
        f'py "{release / "web" / "serveWeb.py"}" '
        '--database "C:\\path\\to\\database.sqlite3"')


if __name__ == "__main__":
    main()
