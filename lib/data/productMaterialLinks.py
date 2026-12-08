from calculateMaterialBudget import calculateAutomaticBudget
from projectTickets.calculateProjectBudget import updateProjectBudget
from projectTickets.loadProjectData import syncProjectPhaseBudgets


def updateAutomaticMaterialBudgets(
        connection, productId, magnitude, price, name=None):
    rows = connection.execute(
        "SELECT id, projectId, totalUnits FROM project_materials "
        "WHERE productId = ?",
        (productId,)).fetchall()
    projectIds = set()
    for identifier, projectId, totalUnits in rows:
        budget = (
            0 if not str(totalUnits).strip()
            else calculateAutomaticBudget(price, totalUnits))
        connection.execute(
            "UPDATE project_materials SET budgetCents = ?, unit = ?, "
            "stage = COALESCE(?, stage), automaticBudget = 2 "
            "WHERE id = ?", (budget, magnitude, name, identifier))
        projectIds.add(projectId)
    for projectId in projectIds:
        syncProjectPhaseBudgets(connection, projectId)
        updateProjectBudget(connection, projectId)


def recalculateProductMaterialBudgets(connection):
    products = connection.execute(
        "SELECT id, concept, magnitude, unitPriceCents "
        "FROM products").fetchall()
    for productId, name, magnitude, price in products:
        updateAutomaticMaterialBudgets(
            connection, productId, magnitude, price, name)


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
