PROJECT_BUDGET_SQL = (
    "COALESCE((SELECT SUM(budgetCents) FROM project_materials "
    "WHERE projectId = projects.id), 0)")


def updateProjectBudget(connection, projectId):
    connection.execute(
        f"UPDATE projects SET estimatedCents = {PROJECT_BUDGET_SQL} WHERE id = ?",
        (projectId,))
