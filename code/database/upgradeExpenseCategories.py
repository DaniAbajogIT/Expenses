from openDatabaseDefaults import DEFAULT_CATEGORIES
from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL
from projectTickets.allocateProjectItems import ensureProjectAllocations
from suggestBudgetName import suggestBudgetName



def ensureCategoryDefinitionSchema(connection, isNewDatabase):
    connection.execute("CREATE TABLE IF NOT EXISTS concepts (name TEXT PRIMARY KEY)")
    if isNewDatabase:
        connection.executemany(
            "INSERT OR IGNORE INTO concepts (name) VALUES (?)",
            ((category,) for category in DEFAULT_CATEGORIES),
        )
    conceptColumns = {row[1] for row in connection.execute("PRAGMA table_info(concepts)")}
    if "color" not in conceptColumns:
        connection.execute("ALTER TABLE concepts ADD COLUMN color TEXT NOT NULL DEFAULT ''")
    if "categoryType" not in conceptColumns:
        connection.execute(
            "ALTER TABLE concepts ADD COLUMN categoryType "
            "TEXT NOT NULL DEFAULT 'Variable'")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS concept_reduction_rules "
        "(id INTEGER PRIMARY KEY, pattern TEXT NOT NULL, replacement TEXT NOT NULL, category TEXT NOT NULL DEFAULT '')"
    )
    ruleColumns = {row[1] for row in connection.execute("PRAGMA table_info(concept_reduction_rules)")}
    if "category" not in ruleColumns:
        connection.execute("ALTER TABLE concept_reduction_rules ADD COLUMN category TEXT NOT NULL DEFAULT ''")
    connection.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute(
        "INSERT OR IGNORE INTO app_settings (key, value) "
        "VALUES ('split_keep_parent_date', '1')")
    keepParentDate = connection.execute(
        "SELECT value FROM app_settings "
        "WHERE key = 'split_keep_parent_date'").fetchone()[0] == "1"
    if keepParentDate:
        connection.execute(
            "UPDATE movements SET date = "
            "(SELECT original.date "
            "FROM decomposition_created_movements created "
            "JOIN decomposition_original_movements original "
            "ON original.movementId = created.movementId "
            "WHERE created.createdMovementId = movements.id) "
            "WHERE id IN "
            "(SELECT created.createdMovementId "
            "FROM decomposition_created_movements created "
            "JOIN decomposition_original_movements original "
            "ON original.movementId = created.movementId) "
            "AND NOT EXISTS "
            "(SELECT 1 FROM movement_original_dates moved "
            "WHERE moved.movementId = movements.id)")
