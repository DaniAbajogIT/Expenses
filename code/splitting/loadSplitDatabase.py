import sqlite3
from pathlib import Path


def loadSplitDatabase(path):
    path = Path(path).resolve()
    connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(movements)")}
        if not {"id", "date", "type", "description", "cents", "account"} <= columns:
            raise ValueError("The database is not in the Expenses format.")
        return (
            connection.execute(
                "SELECT id, date, type, description, cents, account "
                "FROM movements ORDER BY date, id").fetchall(),
            dict(connection.execute(
                "SELECT description, category FROM concept_categories"))
        )
    finally:
        connection.close()
