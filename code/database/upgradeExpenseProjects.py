from openDatabaseDefaults import DEFAULT_CATEGORIES
from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL
from projectTickets.allocateProjectItems import ensureProjectAllocations
from suggestBudgetName import suggestBudgetName



def ensureProjectSchema(connection):
    connection.execute(
        "CREATE TABLE IF NOT EXISTS projects "
        "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, "
        "estimatedCents INTEGER NOT NULL DEFAULT 0, "
        "status TEXT NOT NULL DEFAULT 'Planned', "
        "progress INTEGER NOT NULL DEFAULT 0, "
        "budgetCreated INTEGER NOT NULL DEFAULT 0, "
        "days INTEGER NOT NULL DEFAULT 1, "
        "sortOrder INTEGER NOT NULL DEFAULT 0, "
        "variosBudgetCents INTEGER NOT NULL DEFAULT 0, manualBudgetCents INTEGER)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS project_materials "
        "(id INTEGER PRIMARY KEY, projectId INTEGER NOT NULL, parentId INTEGER, "
        "stage TEXT NOT NULL, startDate TEXT NOT NULL, "
        "days INTEGER NOT NULL CHECK(days > 0), "
        "budgetCents INTEGER NOT NULL, status TEXT NOT NULL, "
        "sortOrder INTEGER NOT NULL DEFAULT 0, "
        "progress INTEGER NOT NULL DEFAULT 0, productId INTEGER, "
        "totalUnits TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT '', "
        "automaticBudget INTEGER NOT NULL DEFAULT 0)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS project_movements "
        "(projectId INTEGER NOT NULL, movementId INTEGER PRIMARY KEY)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS project_movements_project "
        "ON project_movements(projectId)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS project_material_movements "
        "(materialId INTEGER NOT NULL, movementId INTEGER PRIMARY KEY)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS project_material_movements_material "
        "ON project_material_movements(materialId)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS project_material_parent "
        "ON project_materials(parentId)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS project_material_project "
        "ON project_materials(projectId)")


def ensureTicketCatalogSchema(connection):
    connection.execute(
        "CREATE TABLE IF NOT EXISTS tickets "
        "(id INTEGER PRIMARY KEY, movementId INTEGER UNIQUE, "
        "name TEXT NOT NULL DEFAULT '', supplier TEXT NOT NULL DEFAULT '', "
        "notes TEXT NOT NULL DEFAULT '')")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS tickets_movement ON tickets(movementId)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS products "
        "(id INTEGER PRIMARY KEY, concept TEXT NOT NULL, "
        "magnitude TEXT NOT NULL, unitPriceCents INTEGER NOT NULL, "
        "supplier TEXT NOT NULL DEFAULT '')")
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS products_unique_name "
        "ON products(concept COLLATE NOCASE)")
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS products_unique_trimmed_name "
        "ON products(trim(concept) COLLATE NOCASE)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS suppliers "
        "(id INTEGER PRIMARY KEY, name TEXT NOT NULL "
        "COLLATE NOCASE UNIQUE)")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS movement_items "
        "(id INTEGER PRIMARY KEY, ticketId INTEGER NOT NULL, "
        "concept TEXT NOT NULL, magnitude TEXT NOT NULL DEFAULT '', "
        "unitPriceCents INTEGER NOT NULL, units TEXT NOT NULL, "
        "totalCents INTEGER NOT NULL, projectId INTEGER, "
        "materialId INTEGER, supplier TEXT NOT NULL DEFAULT '', "
        "productId INTEGER)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS movement_items_ticket "
        "ON movement_items(ticketId)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS movement_items_product "
        "ON movement_items(productId)")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS movement_items_project_material "
        "ON movement_items(projectId, materialId)")
