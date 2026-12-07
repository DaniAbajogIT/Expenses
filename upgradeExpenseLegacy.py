from openDatabaseDefaults import DEFAULT_CATEGORIES
from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL
from projectTickets.allocateProjectItems import ensureProjectAllocations
from suggestBudgetName import suggestBudgetName
from upgradeExpenseApplication import ensureApplicationSchema
from upgradeExpenseFoundation import ensureConceptSchema
from upgradeExpenseFoundation import ensureIncomeCorrectionSchema
from upgradeExpenseFoundation import ensureMovementSchema
from upgradeExpenseRelations import validateProjectSchema


def migrateLegacySplits(connection, legacyDetails, legacyOriginalConcepts, legacyColumns):
    oldSplits = connection.execute(
        "SELECT DISTINCT d.movementId FROM movement_decompositions d "
        "JOIN movements m ON m.id = d.movementId "
        "LEFT JOIN decomposition_original_movements o "
        "ON o.movementId = d.movementId WHERE o.movementId IS NULL"
    ).fetchall() if legacyDetails else []
    for (movementId,) in oldSplits:
        original = connection.execute(
            "SELECT date, type, description, cents, account, duplicateAccepted "
            "FROM movements WHERE id = ?", (movementId,)).fetchone()
        if original is None: continue
        originalConcept = connection.execute(
            "SELECT originalConcept FROM decomposition_original_concepts "
            "WHERE movementId = ?", (movementId,)).fetchone() \
            if legacyOriginalConcepts else None
        override = (originalConcept[0] if originalConcept and
                    originalConcept[0] != original[2] else "")
        connection.execute(
            "INSERT INTO decomposition_original_movements "
            "(movementId, date, type, description, cents, account, "
            "duplicateAccepted, originalConcept) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (movementId, *original, override))
        category = connection.execute(
            "SELECT category FROM concept_categories WHERE description = ?",
            (original[2],)).fetchone()
        factorColumn = "factor" if "factor" in legacyColumns else "0.5"
        accountColumn = "sourceAccount" if "sourceAccount" in legacyColumns else "''"
        for detail in connection.execute(
                "SELECT sourceDate, sourceDescription, sourceCents, "
                f"{factorColumn}, {accountColumn} "
                "FROM movement_decompositions "
                "WHERE movementId = ? ORDER BY id", (movementId,)).fetchall():
            cents = int(detail[2] * detail[3])
            cursor = connection.execute(
                "INSERT INTO movements (date, type, description, cents, account) "
                "VALUES (?, ?, ?, ?, ?)",
                (detail[0], original[1], detail[1], cents,
                 detail[4] or original[4]))
            connection.execute(
                "INSERT INTO decomposition_created_movements "
                "(movementId, createdMovementId) VALUES (?, ?)",
                (movementId, cursor.lastrowid))
            connection.execute(
                "UPDATE concept_categories SET category = ? WHERE description = ?",
                (category[0] if category else "", detail[1]))
        connection.execute("DELETE FROM movements WHERE id = ?", (movementId,))
    connection.execute(
        "UPDATE decomposition_original_movements SET originalConcept = '' "
        "WHERE originalConcept = description")
    connection.execute("DROP TABLE IF EXISTS movement_decompositions")
    connection.execute("DROP TABLE IF EXISTS decomposition_original_concepts")


def upgradeExpenseDatabase(connection):
    validateProjectSchema(connection)
    trigger = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'trigger' "
        "AND name = 'delete_movement_relations'").fetchone()
    if trigger and "project_budget_movements" in (trigger[0] or "").casefold():
        if not connection.in_transaction: connection.execute("BEGIN")
        connection.execute("DROP TRIGGER delete_movement_relations")
    (isNewDatabase, legacyDetails, legacyOriginalConcepts,
     legacyColumns, vacuumNeeded) = ensureMovementSchema(connection)
    ensureConceptSchema(connection, isNewDatabase)
    ensureIncomeCorrectionSchema(connection)
    ensureApplicationSchema(connection)
    migrateLegacySplits(
        connection, legacyDetails, legacyOriginalConcepts, legacyColumns)
    return vacuumNeeded
