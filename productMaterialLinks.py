from calculateMaterialBudget import calculateAutomaticBudget
from projectTickets.calculateProjectBudget import updateProjectBudget


def updateAutomaticMaterialBudgets(
        connection, productId, magnitude, price):
    rows = connection.execute(
        "SELECT id, projectId, totalUnits FROM project_materials "
        "WHERE productId = ? AND automaticBudget = 2",
        (productId,)).fetchall()
    projectIds = set()
    for identifier, projectId, totalUnits in rows:
        budget = (
            0 if not str(totalUnits).strip()
            else calculateAutomaticBudget(price, totalUnits))
        connection.execute(
            "UPDATE project_materials SET budgetCents = ?, unit = ? "
            "WHERE id = ?", (budget, magnitude, identifier))
        projectIds.add(projectId)
    for projectId in projectIds:
        updateProjectBudget(connection, projectId)


def recalculateProductMaterialBudgets(connection):
    products = connection.execute(
        "SELECT id, magnitude, unitPriceCents FROM products").fetchall()
    for productId, magnitude, price in products:
        updateAutomaticMaterialBudgets(
            connection, productId, magnitude, price)


def productMaterialUsageRows(connection, identifier):
    return connection.execute(
        "SELECT material.id, project.name, material.stage, "
        "material.totalUnits, material.unit, material.budgetCents, "
        "material.automaticBudget, product.unitPriceCents, "
        "product.supplier "
        "FROM project_materials material "
        "JOIN projects project ON project.id = material.projectId "
        "JOIN products product ON product.id = material.productId "
        "WHERE material.productId = ? "
        "ORDER BY project.name, material.sortOrder, material.id",
        (identifier,)).fetchall()
