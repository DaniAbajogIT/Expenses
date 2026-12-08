from calculateMaterialBudget import calculateAutomaticBudget
from projectTickets.loadProjectData import (
    isProjectPhase, syncProjectPhaseBudgets,
    syncProjectPhaseProgress)


def saveMaterial(
        connection, projectId, name, productId=None, totalUnits=None,
        identifier=None, status=None, progress=None,
        startDate=None, days=None, budget="", unit=None,
        clearProduct=False, automaticBudget=None):
    if connection.execute(
            "SELECT 1 FROM projects WHERE id = ?",
            (projectId,)).fetchone() is None:
        raise ValueError("The selected project no longer exists.")
    name = " ".join(name.split())
    if not name: raise ValueError("Enter a material name.")
    previous = (
        connection.execute(
            "SELECT status, progress, startDate, days, productId, "
            "totalUnits, budgetCents, unit, automaticBudget "
            "FROM project_materials WHERE id = ? AND projectId = ?",
            (identifier, projectId)).fetchone()
        if identifier is not None else None)
    if identifier is not None and previous is None:
        raise ValueError("The material no longer exists.")
    explicitProgress = progress is not None
    status = status or (previous[0] if previous else "Open")
    progress = progress if progress is not None else (
        previous[1] if previous else 0)
    startDate = validateDate(
        startDate or (previous[2] if previous else date.today().isoformat()))
    days = int(days if days is not None else (
        previous[3] if previous else 1))
    if days < 1: raise ValueError("Days must be at least 1.")
    if status not in (*PROJECT_STATUSES, "Open", "Closed"):
        raise ValueError("Choose a valid status.")
    try: progress = int(progress)
    except (TypeError, ValueError):
        raise ValueError("Progress must be a percentage from 0 to 100.") from None
    if not 0 <= progress <= 100:
        raise ValueError("Progress must be a percentage from 0 to 100.")
    if explicitProgress or previous is None:
        status = "Closed" if progress == 100 else "Open"
    totalUnits = (
        previous[5] if totalUnits is None and previous
        else str(totalUnits or "").strip())
    if unit is None:
        unit = previous[7] if previous else ""
    unit = " ".join(str(unit).split())
    phase = isProjectPhase(name)
    if phase:
        productId = None
        clearProduct = True
        totalUnits = ""
        unit = "days"
    if productId is None and previous is not None and not clearProduct:
        productId = previous[4]
    if phase:
        budgetCents = 0
        automaticBudget = 0
    elif productId is not None:
        product = connection.execute(
            "SELECT unitPriceCents, magnitude FROM products WHERE id = ?",
            (productId,)).fetchone()
        if product is None:
            raise ValueError("The selected product no longer exists.")
        unit = product[1]
        budgetCents = (
            0 if not str(totalUnits).strip()
            else calculateAutomaticBudget(
                product[0], totalUnits))
        automaticBudget = 2
    else:
        budgetCents = (
            abs(parseBankAmount(budget)) if str(budget).strip()
            else 0 if clearProduct
            else previous[6] if previous else 0)
        automaticBudget = (
            previous[8] if previous and budgetCents == previous[6]
            else 0)
    with connection:
        if identifier is None:
            sortOrder = connection.execute(
                "SELECT COALESCE(MAX(sortOrder), 0) + 1 "
                "FROM project_materials WHERE projectId = ?",
                (projectId,)).fetchone()[0]
            identifier = connection.execute(
                "INSERT INTO project_materials "
                "(projectId, parentId, stage, startDate, days, budgetCents, "
                "status, sortOrder, progress, productId, totalUnits, unit, "
                "automaticBudget) "
                "VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (projectId, name, startDate, days, budgetCents, status,
                 sortOrder, progress, productId, totalUnits, unit,
                 automaticBudget)).lastrowid
        else:
            connection.execute(
                "UPDATE project_materials SET stage = ?, startDate = ?, "
                "days = ?, budgetCents = ?, status = ?, progress = ?, "
                "productId = ?, totalUnits = ?, unit = ?, "
                "automaticBudget = ? "
                "WHERE id = ? AND projectId = ?",
                (name, startDate, days, budgetCents, status, progress,
                 productId, totalUnits, unit, int(automaticBudget),
                 identifier, projectId))
        syncProjectPhaseProgress(connection, projectId)
        syncProjectPhaseBudgets(connection, projectId)
        updateProjectBudget(connection, projectId)
    return identifier
