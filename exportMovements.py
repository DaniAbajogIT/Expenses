import csv
from pathlib import Path

from getMovements import getMovements
from showConceptRules import cleanConceptMetadata


def movementExportRows(connection):
    concepts = dict(connection.execute(
        "SELECT movementId, concept FROM movement_concepts"))
    categories = dict(connection.execute(
        "SELECT description, category FROM concept_categories"))
    rows = []
    for identifier, movementDate, movementType, description, cents, account in \
            getMovements(connection):
        concept = cleanConceptMetadata(
            concepts.get(identifier, description))
        category = categories.get(concept, categories.get(description, ""))
        signedCents = (
            -cents if movementType in ("Gasto", "Expense")
            else cents)
        amount = (
            f"-{cents // 100},{cents % 100:02d}"
            if signedCents < 0
            else f"{cents // 100},{cents % 100:02d}")
        rows.append((
            identifier, movementDate, movementType, concept,
            description, category, account, amount))
    return rows


def exportMovements(connection, path):
    rows = movementExportRows(connection)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow((
            "ID", "Date", "Type", "Concept", "Original description",
            "Category", "Account", "Amount"))
        writer.writerows(rows)
    return len(rows)
