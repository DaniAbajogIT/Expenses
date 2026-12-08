PROJECT_BUDGET_SQL = (
    "COALESCE((SELECT SUM(budgetCents) FROM project_materials "
    "WHERE projectId = projects.id "
    "AND NOT (stage GLOB '*[ABCDEFGHIJKLMNOPQRSTUVWXYZ]*' "
    "AND stage NOT GLOB '*[abcdefghijklmnopqrstuvwxyz]*')), 0)")


def updateProjectBudget(connection, projectId):
    connection.execute(
        f"UPDATE projects SET estimatedCents = {PROJECT_BUDGET_SQL} WHERE id = ?",
        (projectId,))
