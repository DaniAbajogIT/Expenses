from openDatabaseDefaults import DEFAULT_CATEGORIES
from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL
from projectTickets.allocateProjectItems import ensureProjectAllocations
from suggestBudgetName import suggestBudgetName
from upgradeExpenseCategories import ensureCategoryDefinitionSchema


def ensureMovementSchema(connection):
    isNewDatabase = not connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'movements'"
    ).fetchone()
    connection.execute(
        "CREATE TABLE IF NOT EXISTS movements "
        "(id INTEGER PRIMARY KEY, date TEXT NOT NULL, type TEXT NOT NULL, "
        "description TEXT NOT NULL, cents INTEGER NOT NULL, account TEXT NOT NULL DEFAULT '', "
        "duplicateAccepted INTEGER NOT NULL DEFAULT 0)"
    )
    columns = {row[1] for row in connection.execute("PRAGMA table_info(movements)")}
    if not {"id", "date", "type", "description", "cents"}.issubset(columns):
        raise ValueError("The database is not in the Expenses format.")
    if "account" not in columns:
        connection.execute("ALTER TABLE movements ADD COLUMN account TEXT NOT NULL DEFAULT ''")
    if "duplicateAccepted" not in columns:
        connection.execute("ALTER TABLE movements ADD COLUMN duplicateAccepted INTEGER NOT NULL DEFAULT 0")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS movements_date_id "
        "ON movements (date DESC, id DESC)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS movements_description "
        "ON movements (description)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS movements_duplicate_accepted "
        "ON movements (id) WHERE duplicateAccepted = 1")
    tables = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    legacyDetails = "movement_decompositions" in tables
    legacyOriginalConcepts = "decomposition_original_concepts" in tables
    vacuumNeeded = legacyDetails or legacyOriginalConcepts
    legacyColumns = {row[1] for row in connection.execute(
        "PRAGMA table_info(movement_decompositions)")} if legacyDetails else set()
    return (
            isNewDatabase, legacyDetails, legacyOriginalConcepts,
            legacyColumns, vacuumNeeded)


def ensureConceptSchema(connection, isNewDatabase):
    ensureConceptMappingSchema(connection)
    ensureSplitHistorySchema(connection)
    ensureCategoryDefinitionSchema(connection, isNewDatabase)


def ensureConceptMappingSchema(connection):
    connection.execute(
        "CREATE TABLE IF NOT EXISTS concept_categories "
        "(description TEXT PRIMARY KEY, category TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS movement_concepts "
        "(movementId INTEGER PRIMARY KEY, concept TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS delete_movement_concept AFTER DELETE ON movements "
        "BEGIN DELETE FROM movement_concepts WHERE movementId = OLD.id; END"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS movement_original_dates "
        "(movementId INTEGER PRIMARY KEY, date TEXT NOT NULL)")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS delete_movement_original_date "
        "AFTER DELETE ON movements BEGIN DELETE FROM "
        "movement_original_dates WHERE movementId = OLD.id; END")


def ensureSplitHistorySchema(connection):
    connection.execute(
        "CREATE TABLE IF NOT EXISTS decomposition_original_movements "
        "(movementId INTEGER PRIMARY KEY, date TEXT NOT NULL, type TEXT NOT NULL, "
        "description TEXT NOT NULL, cents INTEGER NOT NULL, "
        "account TEXT NOT NULL, duplicateAccepted INTEGER NOT NULL, "
        "originalConcept TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS decomposition_created_movements "
        "(movementId INTEGER NOT NULL, createdMovementId INTEGER PRIMARY KEY)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS decomposition_created_original "
        "ON decomposition_created_movements (movementId)")
    connection.execute(
        "DELETE FROM movement_concepts "
        "WHERE movementId IN "
        "(SELECT createdMovementId "
        "FROM decomposition_created_movements) "
        "AND concept IN "
        "(SELECT m.description || ' (split remainder)' "
        "FROM movements m)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS decomposition_child_sources "
        "(createdMovementId INTEGER PRIMARY KEY, sourceDatabase TEXT NOT NULL, "
        "sourceDate TEXT NOT NULL, sourceDescription TEXT NOT NULL, "
        "sourceCents INTEGER NOT NULL, sourceAccount TEXT NOT NULL)")


def ensureIncomeCorrectionSchema(connection):
    connection.execute(
        "CREATE TABLE IF NOT EXISTS income_corrections "
        "(expenseMovementId INTEGER PRIMARY KEY, "
        "incomeMovementId INTEGER NOT NULL, "
        "expenseCents INTEGER NOT NULL, "
        "incomeBeforeCents INTEGER NOT NULL)")
