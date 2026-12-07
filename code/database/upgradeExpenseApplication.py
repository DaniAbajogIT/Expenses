from openDatabaseDefaults import DEFAULT_CATEGORIES
from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL
from projectTickets.allocateProjectItems import ensureProjectAllocations
from suggestBudgetName import suggestBudgetName
from upgradeExpenseProjects import ensureProjectSchema
from upgradeExpenseRelations import ensureRelationConstraints
from upgradeExpenseProjects import ensureTicketCatalogSchema
from manageProducts import recalculateProductMaterialBudgets


def ensureApplicationDefaults(connection):
    connection.execute(
        "INSERT INTO category_budget_periods (startDate, endDate, autoEnd) "
        "SELECT NULL, NULL, 1 WHERE NOT EXISTS "
        "(SELECT 1 FROM category_budget_periods) AND NOT EXISTS "
        "(SELECT 1 FROM app_settings WHERE key = 'budgets_cleared' AND value = '1')")
    periods = list(connection.execute("SELECT id, name FROM category_budget_periods ORDER BY id"))
    names = [name for _, name in periods if (name or "").strip()]
    for identifier, name in periods:
        if (name or "").strip(): continue
        name = suggestBudgetName(names)
        connection.execute("UPDATE category_budget_periods SET name = ? WHERE id = ?", (name, identifier))
        names.append(name)
    if not connection.execute(
            "SELECT 1 FROM app_settings "
            "WHERE key = 'default_reduction_rules'").fetchone():
        if not connection.execute(
                "SELECT 1 FROM concept_reduction_rules "
                "WHERE lower(pattern) = 'amazon'").fetchone():
            connection.execute(
                "INSERT INTO concept_reduction_rules "
                "(pattern, replacement) VALUES ('amazon', 'Amazon')")
        connection.execute(
            "INSERT INTO app_settings (key, value) "
            "VALUES ('default_reduction_rules', '1')")
    connection.execute(
        "INSERT OR IGNORE INTO concepts (name) "
        "SELECT DISTINCT category FROM concept_categories "
        "WHERE category != ''")


def ensureApplicationTriggers(connection):
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS delete_project_view_settings "
        "AFTER DELETE ON projects BEGIN DELETE FROM app_settings WHERE key IN "
        "('view_materials' || OLD.id || 'Order', 'view_materials' || OLD.id || 'Columns', "
        "'view_materials' || OLD.id || 'Text', 'view_materials' || OLD.id || 'Filters'); END")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS delete_ticket_items "
        "AFTER DELETE ON tickets BEGIN "
        "DELETE FROM movement_items WHERE ticketId = OLD.id; END")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS delete_movement_ticket "
        "AFTER DELETE ON movements BEGIN "
        "UPDATE tickets SET movementId = NULL "
        "WHERE movementId = OLD.id; END")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS delete_movement_relations "
        "AFTER DELETE ON movements BEGIN "
        "DELETE FROM project_movements WHERE movementId = OLD.id; "
        "DELETE FROM project_material_movements WHERE movementId = OLD.id; "
        "DELETE FROM income_corrections WHERE expenseMovementId = OLD.id "
        "OR incomeMovementId = OLD.id; END")
    ensureRelationConstraints(connection)
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS add_movement_concept AFTER INSERT ON movements "
        "BEGIN INSERT OR IGNORE INTO concept_categories (description, category) VALUES (NEW.description, ''); END"
    )


def ensureApplicationSchema(connection):
    connection.execute(
        "CREATE TABLE IF NOT EXISTS category_merges "
        "(member TEXT PRIMARY KEY, target TEXT NOT NULL)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS category_budget_periods "
        "(id INTEGER PRIMARY KEY, startDate TEXT, endDate TEXT, name TEXT NOT NULL DEFAULT '')")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(category_budget_periods)")}
    if "name" not in columns:
        connection.execute("ALTER TABLE category_budget_periods ADD COLUMN name TEXT NOT NULL DEFAULT ''")
    definition = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'category_budget_periods'").fetchone()[0]
    if "CHECK" in definition.upper():
        if columns - {"id", "startDate", "endDate", "name"}:
            raise ValueError("Cannot migrate budget periods with extra columns.")
        normalized = "".join(definition.casefold().split())
        expected = ("createtablecategory_budget_periods(idintegerprimarykey,startdatetext,enddatetext,"
                    "nametextnotnulldefault'',check((startdateisnullandenddateisnull)or"
                    "(startdateisnotnullandenddateisnotnull)))")
        if normalized != expected:
            raise ValueError("Cannot migrate budget periods with an unsupported schema.")
        objects = [row[0] for row in connection.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name = 'category_budget_periods' "
            "AND type IN ('index', 'trigger') AND sql IS NOT NULL")]
        connection.execute(
            "CREATE TABLE category_budget_periods_new "
            "(id INTEGER PRIMARY KEY, startDate TEXT, endDate TEXT, name TEXT NOT NULL DEFAULT '')")
        connection.execute(
            "INSERT INTO category_budget_periods_new (id, startDate, endDate, name) "
            "SELECT id, startDate, endDate, name FROM category_budget_periods")
        connection.execute("DROP TABLE category_budget_periods")
        connection.execute("ALTER TABLE category_budget_periods_new RENAME TO category_budget_periods")
        for sql in objects: connection.execute(sql)
    columns = {row[1] for row in connection.execute("PRAGMA table_info(category_budget_periods)")}
    if "autoEnd" not in columns:
        connection.execute("ALTER TABLE category_budget_periods ADD COLUMN autoEnd INTEGER NOT NULL DEFAULT 0")
        connection.execute("UPDATE category_budget_periods SET autoEnd = 1 WHERE endDate IS NULL")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS category_budgets "
        "(category TEXT NOT NULL, budgetPeriodId INTEGER NOT NULL, "
        "cents INTEGER NOT NULL, PRIMARY KEY(category, budgetPeriodId))")
    ensureProjectSchema(connection)
    ensureTicketCatalogSchema(connection)
    ensureProjectAllocations(connection)
    recalculateProductMaterialBudgets(connection)
    connection.execute(f"UPDATE projects SET estimatedCents = {PROJECT_BUDGET_SQL}")
    ensureApplicationTriggers(connection)
    ensureApplicationDefaults(connection)
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS update_movement_concept AFTER UPDATE OF description ON movements "
        "BEGIN INSERT OR IGNORE INTO concept_categories (description, category) VALUES (NEW.description, ''); END"
    )
