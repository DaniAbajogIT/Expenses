import argparse
import sqlite3
from pathlib import Path


def migrateLegacyCategoryReferencesOnOpen(connection):
    exists = connection.execute(
        "SELECT 1 FROM sqlite_master "
        "WHERE type = 'table' AND name = 'category_reference'").fetchone()
    if not exists: return 0
    rows = connection.execute(
        "SELECT concept, category FROM category_reference "
        "WHERE category != ''").fetchall()
    connection.executemany(
        "INSERT INTO concept_categories (description, category) "
        "VALUES (?, ?) ON CONFLICT(description) DO UPDATE "
        "SET category = excluded.category "
        "WHERE concept_categories.category = ''",
        rows)
    connection.execute("DROP TABLE category_reference")
    return len(rows)


def migrateLegacyCategoryReferences(path):
    connection = sqlite3.connect(path)
    try:
        count = migrateLegacyCategoryReferencesOnOpen(connection)
        connection.commit()
        return count
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Migrate legacy category references once.")
    parser.add_argument("databases", nargs="+", type=Path)
    arguments = parser.parse_args()
    for database in arguments.databases:
        count = migrateLegacyCategoryReferences(database)
        print(f"{database}: migrated {count} legacy mapping(s)")
