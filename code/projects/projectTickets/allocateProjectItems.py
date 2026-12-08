from projectTickets.calculateProjectBudget import PROJECT_BUDGET_SQL


def ensureProjectAllocations(connection):
    connection.execute("DROP VIEW IF EXISTS project_item_allocations")
    connection.execute("DROP VIEW IF EXISTS project_item_allocation_targets")
    connection.execute(
        "CREATE VIEW project_item_allocation_targets AS "
        "SELECT mi.id AS itemId, material.id AS materialId, "
        "material.sortOrder, mi.totalCents "
        "FROM movement_items mi JOIN project_materials material ON "
        "material.stage GLOB '*[abcdefghijklmnopqrstuvwxyz]*' OR "
        "material.stage NOT GLOB '*[ABCDEFGHIJKLMNOPQRSTUVWXYZ]*' "
        "WHERE material.projectId = COALESCE("
        "(SELECT projectId FROM project_materials "
        "WHERE id = mi.materialId), mi.projectId) "
        "AND ("
        "((mi.materialId IS NULL OR mi.materialId <= 0) "
        "AND mi.projectId > 0) "
        "OR (mi.materialId > 0 AND material.id = mi.materialId) "
        "OR EXISTS ("
        "SELECT 1 FROM project_materials phase "
        "WHERE phase.id = mi.materialId "
        "AND phase.stage GLOB '*[ABCDEFGHIJKLMNOPQRSTUVWXYZ]*' "
        "AND phase.stage NOT GLOB '*[abcdefghijklmnopqrstuvwxyz]*' "
        "AND (material.sortOrder, material.id) > "
        "(phase.sortOrder, phase.id) "
        "AND NOT EXISTS ("
        "SELECT 1 FROM project_materials nextPhase "
        "WHERE nextPhase.projectId = phase.projectId "
        "AND (nextPhase.sortOrder, nextPhase.id) > "
        "(phase.sortOrder, phase.id) "
        "AND (nextPhase.sortOrder, nextPhase.id) < "
        "(material.sortOrder, material.id) "
        "AND nextPhase.stage GLOB '*[ABCDEFGHIJKLMNOPQRSTUVWXYZ]*' "
        "AND nextPhase.stage NOT GLOB '*[abcdefghijklmnopqrstuvwxyz]*')))")
    connection.execute(
        "CREATE VIEW project_item_allocations AS "
        "SELECT itemId, materialId, "
        "(CASE WHEN totalCents < 0 THEN -1 ELSE 1 END) * ("
        "ABS(totalCents) / COUNT(*) OVER (PARTITION BY itemId) + "
        "CASE WHEN ROW_NUMBER() OVER ("
        "PARTITION BY itemId ORDER BY sortOrder, materialId) <= "
        "ABS(totalCents) % COUNT(*) OVER (PARTITION BY itemId) "
        "THEN 1 ELSE 0 END) AS cents "
        "FROM project_item_allocation_targets"
    )
    newProject = (
        "COALESCE((SELECT projectId FROM project_materials "
        "WHERE id = NEW.materialId), NEW.projectId)")
    oldProject = (
        "COALESCE((SELECT projectId FROM project_materials "
        "WHERE id = OLD.materialId), OLD.projectId)")
    for action, scope in (
            ("INSERT", newProject),
            ("DELETE", oldProject),
            ("UPDATE OF projectId, materialId, totalCents",
             f"{oldProject}, {newProject}")):
        name = action.split()[0].lower()
        connection.execute(
            f"DROP TRIGGER IF EXISTS allocate_project_item_{name}")
        connection.execute(
            f"CREATE TRIGGER allocate_project_item_{name} "
            f"AFTER {action} ON movement_items BEGIN "
            f"{ensureFallbackSql(scope)} "
            f"{updateAutomaticBudgetsSql(scope)} "
            f"UPDATE projects SET estimatedCents = {PROJECT_BUDGET_SQL} "
            f"WHERE id IN ({scope}); END")
    for action, scope in (
            ("INSERT", "NEW.projectId"),
            ("DELETE", "OLD.projectId")):
        name = action.lower()
        connection.execute(
            f"DROP TRIGGER IF EXISTS allocate_project_material_{name}")
        connection.execute(
            f"CREATE TRIGGER allocate_project_material_{name} "
            f"AFTER {action} ON project_materials BEGIN "
            f"{ensureFallbackSql(scope)} "
            f"{updateAutomaticBudgetsSql(scope)} "
            f"UPDATE projects SET estimatedCents = {PROJECT_BUDGET_SQL} "
            f"WHERE id IN ({scope}); END")
    connection.execute(updateAutomaticBudgetsSql(
        "SELECT id FROM projects"))


def ensureFallbackSql(scope):
    return (
        "INSERT INTO project_materials "
        "(projectId, stage, startDate, days, budgetCents, status, "
        "sortOrder, progress, automaticBudget, totalUnits, unit) "
        "SELECT p.id, 'Varios', date('now', 'localtime'), 1, "
        "0, 'Planned', 1, 0, 1, '1', 'units' "
        f"FROM projects p WHERE p.id IN ({scope}) AND "
        "EXISTS (SELECT 1 FROM movement_items mi WHERE mi.projectId = p.id "
        "AND (mi.materialId IS NULL OR mi.materialId <= 0)) AND "
        "NOT EXISTS (SELECT 1 FROM project_materials material "
        "WHERE material.projectId = p.id);")


def updateAutomaticBudgetsSql(scope):
    return (
        "UPDATE project_materials SET budgetCents = COALESCE("
        "(SELECT SUM(allocation.cents) FROM project_item_allocations allocation "
        "WHERE allocation.materialId = project_materials.id), 0) "
        f"WHERE automaticBudget = 1 AND projectId IN ({scope});")


