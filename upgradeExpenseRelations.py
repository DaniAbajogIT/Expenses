from openDatabaseDefaults import DEFAULT_CATEGORIES
from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL
from projectTickets.allocateProjectItems import ensureProjectAllocations
from suggestBudgetName import suggestBudgetName



def validateProjectSchema(connection):
    requiredColumns = {
        "projects": {"id", "name", "estimatedCents", "status",
                     "progress", "budgetCreated", "days", "sortOrder",
                     "variosBudgetCents", "manualBudgetCents"},
        "project_materials": {"id", "projectId", "parentId", "stage",
                            "startDate", "days", "budgetCents", "status", "sortOrder",
                            "progress", "productId", "totalUnits", "unit", "automaticBudget"},
        "tickets": {"id", "movementId", "name", "supplier", "notes"},
        "movement_items": {"id", "ticketId", "concept", "magnitude",
                           "unitPriceCents", "units", "totalCents",
                           "projectId", "materialId", "supplier", "productId"},
        "products": {"id", "concept", "magnitude", "unitPriceCents", "supplier"},
        "suppliers": {"id", "name"},
        "project_movements": {"projectId", "movementId"},
        "project_material_movements": {"materialId", "movementId"},
    }
    tables = {
        row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
    legacyTables = {"project_budgets", "project_budget_movements",
                    "project_tasks", "project_task_movements", "ticket_records"}
    legacy = tables & legacyTables
    if legacy:
        raise ValueError(f"Incompatible legacy schema in {sorted(legacy)[0]}; data was not removed.")
    legacyTriggers = {
        "update_project_budget_item_insert", "update_project_budget_item_update",
        "update_project_budget_item_delete", "insert_task_project",
        "update_task_project", "insert_task_movement", "update_task_movement"}
    triggers = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'trigger'")}
    if triggers & legacyTriggers:
        raise ValueError("Incompatible legacy project triggers; data was not removed.")
    for table, required in requiredColumns.items():
        if table in tables and not required.issubset(
                {row[1] for row in connection.execute(
                    f"PRAGMA table_info({table})")}):
            raise ValueError(f"Incompatible project schema in {table}; data was not removed.")
    if "tickets" in tables and {
            "projectId", "materialId", "projectBudgetId"} & {
                row[1] for row in connection.execute("PRAGMA table_info(tickets)")}:
        raise ValueError("Incompatible ticket schema; data was not removed.")
    if "movement_items" in tables and {"movementId", "projectBudgetId"} & {
            row[1] for row in connection.execute("PRAGMA table_info(movement_items)")}:
        raise ValueError("Incompatible item schema; data was not removed.")
    if "tickets" in tables:
        movementRequired = next(
            row[3] for row in connection.execute("PRAGMA table_info(tickets)")
            if row[1] == "movementId")
        movementUnique = any(
            index[2] and not index[4] and
            [column[0] for column in connection.execute(
                "SELECT name FROM pragma_index_info(?) ORDER BY seqno",
                (index[1],))] == ["movementId"]
            for index in connection.execute("PRAGMA index_list(tickets)"))
        if movementRequired or not movementUnique:
            raise ValueError("Incompatible ticket schema; data was not removed.")
    if "products" in tables and connection.execute(
            "SELECT 1 FROM products GROUP BY trim(concept) COLLATE NOCASE "
            "HAVING COUNT(*) > 1 LIMIT 1").fetchone():
        raise ValueError("Incompatible product catalog; data was not removed.")


def ensureRelationConstraints(connection):
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS insert_material_project "
        "BEFORE INSERT ON project_materials "
        "WHEN NEW.projectId IS NULL OR NOT EXISTS "
        "(SELECT 1 FROM projects WHERE id = NEW.projectId) "
        "BEGIN SELECT RAISE(ABORT, 'Material requires a valid project'); END")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS update_material_project "
        "BEFORE UPDATE OF projectId ON project_materials "
        "WHEN NEW.projectId IS NULL OR NOT EXISTS "
        "(SELECT 1 FROM projects WHERE id = NEW.projectId) "
        "BEGIN SELECT RAISE(ABORT, 'Material requires a valid project'); END")
    for operation in ("insert", "update"):
        connection.execute(
            f"DROP TRIGGER IF EXISTS {operation}_ticket_movement")
        event = "INSERT" if operation == "insert" else (
            "UPDATE OF movementId")
        connection.execute(
            f"CREATE TRIGGER {operation}_ticket_movement "
            f"BEFORE {event} ON tickets "
            "WHEN NEW.movementId IS NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM movements WHERE id = NEW.movementId) "
            "BEGIN SELECT RAISE(ABORT, 'Ticket requires a movement'); END")
        connection.execute(
            f"DROP TRIGGER IF EXISTS {operation}_project_movement")
        event = "INSERT" if operation == "insert" else (
            "UPDATE OF projectId, movementId")
        connection.execute(
            f"CREATE TRIGGER {operation}_project_movement "
            f"BEFORE {event} ON project_movements "
            "WHEN NEW.projectId IS NULL OR NEW.movementId IS NULL "
            "OR NOT EXISTS (SELECT 1 FROM projects "
            "WHERE id = NEW.projectId) "
            "OR NOT EXISTS (SELECT 1 FROM movements "
            "WHERE id = NEW.movementId) "
            "BEGIN SELECT RAISE(ABORT, "
            "'Project movement relation is invalid'); END")
        connection.execute(
            f"DROP TRIGGER IF EXISTS {operation}_material_movement")
        event = "INSERT" if operation == "insert" else (
            "UPDATE OF materialId, movementId")
        connection.execute(
            f"CREATE TRIGGER {operation}_material_movement "
            f"BEFORE {event} ON project_material_movements "
            "WHEN NEW.materialId IS NULL "
            "OR NEW.movementId IS NULL "
            "OR NOT EXISTS (SELECT 1 FROM project_materials "
            "WHERE id = NEW.materialId) "
            "OR NOT EXISTS (SELECT 1 FROM movements "
            "WHERE id = NEW.movementId) "
            "BEGIN SELECT RAISE(ABORT, "
            "'Material movement relation is invalid'); END")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS insert_item_relations "
        "BEFORE INSERT ON movement_items WHEN NEW.ticketId IS NULL "
        "OR NOT EXISTS (SELECT 1 FROM tickets WHERE id = NEW.ticketId) "
        "OR (NEW.projectId > 0 AND NOT EXISTS "
        "(SELECT 1 FROM projects WHERE id = NEW.projectId)) "
        "OR (NEW.materialId > 0 AND NOT EXISTS "
        "(SELECT 1 FROM project_materials WHERE id = NEW.materialId)) "
        "OR (NEW.productId > 0 AND NOT EXISTS "
        "(SELECT 1 FROM products WHERE id = NEW.productId)) "
        "BEGIN SELECT RAISE(ABORT, 'Item relation is invalid'); END")
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS update_item_relations "
        "BEFORE UPDATE OF ticketId, projectId, materialId "
        "ON movement_items WHEN NEW.ticketId IS NULL "
        "OR NOT EXISTS (SELECT 1 FROM tickets WHERE id = NEW.ticketId) "
        "OR (NEW.projectId > 0 AND NOT EXISTS "
        "(SELECT 1 FROM projects WHERE id = NEW.projectId)) "
        "OR (NEW.materialId > 0 AND NOT EXISTS "
        "(SELECT 1 FROM project_materials WHERE id = NEW.materialId)) "
        "OR (NEW.productId > 0 AND NOT EXISTS "
        "(SELECT 1 FROM products WHERE id = NEW.productId)) "
        "BEGIN SELECT RAISE(ABORT, 'Item relation is invalid'); END")
