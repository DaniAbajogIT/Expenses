import sqlite3

from openDatabaseDefaults import DEFAULT_CATEGORIES
from migrateLegacyCategoryReferences import (
    migrateLegacyCategoryReferencesOnOpen)
from upgradeExpenseDatabase import upgradeExpenseDatabase


def openDatabase(path, requireExistingFormat=False):
    connection = sqlite3.connect(path)
    try:
        if requireExistingFormat:
            columns = {
                row[1] for row in connection.execute(
                    "PRAGMA table_info(movements)")}
            if not {
                    "id", "date", "type", "description", "cents"
            }.issubset(columns):
                raise ValueError(
                    "The database is not in the Expenses format.")
        with connection:
            vacuumNeeded = upgradeExpenseDatabase(connection)
            migrateLegacyCategoryReferencesOnOpen(connection)
        if vacuumNeeded: connection.execute("VACUUM")
    except (sqlite3.Error, ValueError):
        connection.close()
        raise
    return connection
