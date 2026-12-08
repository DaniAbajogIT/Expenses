from dataclasses import dataclass

from projectTickets.loadTicketScopes import projectMaterialItemCount


PROJECT_STATUSES = ("Planned", "In progress", "On hold", "Done")


def isProjectPhase(name):
    return bool(name) and name.isupper()


def syncProjectPhaseBudgets(connection, projectId):
    rows = connection.execute(
        "SELECT id, stage, budgetCents FROM project_materials "
        "WHERE projectId = ? ORDER BY sortOrder, id",
        (projectId,)).fetchall()
    phase = None
    updates = []
    for identifier, name, budget in rows:
        if isProjectPhase(name):
            if phase is not None: updates.append((*phase,))
            phase = [identifier, budget, 0]
        elif phase is not None:
            phase[2] += budget
    if phase is not None: updates.append((*phase,))
    connection.executemany(
        "UPDATE project_materials SET budgetCents = ? "
        "WHERE id = ? AND projectId = ? AND budgetCents = ?",
        ((total, identifier, projectId, budget)
         for identifier, budget, total in updates))


def syncProjectPhaseProgress(connection, projectId):
    phaseProgress = None
    updates = []
    rows = connection.execute(
        "SELECT id, stage, progress FROM project_materials "
        "WHERE projectId = ? ORDER BY sortOrder, id",
        (projectId,))
    for identifier, name, progress in rows:
        if isProjectPhase(name): phaseProgress = progress
        elif phaseProgress is not None and progress != phaseProgress:
            updates.append((phaseProgress, identifier))
    if updates:
        connection.executemany(
            "UPDATE project_materials SET progress = ?, "
            "status = CASE WHEN ? >= 100 THEN 'Closed' ELSE 'Open' END "
            "WHERE id = ? AND projectId = ?",
            ((progress, progress, identifier, projectId)
             for progress, identifier in updates))


def getProjectOrderMode(connection):
    row = connection.execute(
        "SELECT value FROM app_settings WHERE key = 'project_order'").fetchone()
    mode = row[0] if row else "manual"
    if mode not in ("manual", "progressAscending", "progressDescending"):
        raise ValueError(f"Invalid project order: {mode}")
    return mode


@dataclass
class Project:
    identifier: int
    name: str
    estimatedCents: int
    status: str
    progress: float
    spentCents: int
    itemCount: int
    days: int


@dataclass
class Material:
    identifier: int
    projectId: int
    name: str
    startDate: str
    days: int
    budgetCents: int
    status: str
    spentCents: int
    remainingCents: int
    itemCount: int
    progress: int
    productId: int | None = None
    totalUnits: str = ""
    unitPriceCents: int = 0
    magnitude: str = ""
    supplier: str = ""


def projectRows(connection):
    rows = connection.execute(
        "SELECT p.id, p.name, p.estimatedCents, p.status, "
        "p.progress, "
        "COALESCE((SELECT SUM(mi.totalCents) FROM movement_items mi "
        "LEFT JOIN project_materials material ON material.id = mi.materialId "
        "WHERE COALESCE(material.projectId, mi.projectId) = p.id), 0) + "
        "COALESCE((SELECT SUM(m.cents) FROM project_movements pm "
        "JOIN movements m ON m.id = pm.movementId "
        "WHERE pm.projectId = p.id AND NOT EXISTS "
        "(SELECT 1 FROM movement_items linked "
        "JOIN tickets linkedTicket ON linkedTicket.id = linked.ticketId "
        "WHERE linkedTicket.movementId = m.id)), 0), "
        "COALESCE((SELECT COUNT(*) FROM movement_items mi "
        "LEFT JOIN project_materials material ON material.id = mi.materialId "
        "WHERE COALESCE(material.projectId, mi.projectId) = p.id), 0) + "
        "COALESCE((SELECT COUNT(*) FROM project_movements pm "
        "WHERE pm.projectId = p.id AND NOT EXISTS "
        "(SELECT 1 FROM movement_items linked "
        "JOIN tickets linkedTicket ON linkedTicket.id = linked.ticketId "
        "WHERE linkedTicket.movementId = pm.movementId)), 0), p.days "
        "FROM projects p ORDER BY p.sortOrder, p.id").fetchall()
    result = []
    for identifier, name, estimated, status, _, spent, lines, days in rows:
        materials = materialRows(connection, identifier)
        calculationMaterials = [
            material for material in materials
            if not isProjectPhase(material.name)]
        if not calculationMaterials: calculationMaterials = materials
        budget = sum(
            material.budgetCents for material in calculationMaterials)
        weighted = sum(
            material.budgetCents * material.progress
            for material in calculationMaterials)
        progress = sum(
            material.progress for material in calculationMaterials)
        value = (
            weighted / budget if budget else
            progress / len(calculationMaterials)
            if calculationMaterials else 0)
        result.append((identifier, name, estimated, "Closed" if value >= 100 else "Open",
                       value, spent, lines, days))
    mode = getProjectOrderMode(connection)
    if mode != "manual":
        result.sort(key=lambda row: row[4], reverse=mode == "progressDescending")
    return result


def projectObjects(connection):
    return [Project(*row) for row in projectRows(connection)]


def projectMaterialRows(connection, projectId):
    rows = connection.execute(
        "SELECT b.id, b.stage, b.startDate, b.days, b.budgetCents, "
        "CASE WHEN b.progress >= 100 THEN 'Closed' ELSE 'Open' END, "
        "COALESCE((SELECT SUM(allocation.cents) "
        "FROM project_item_allocations allocation "
        "WHERE allocation.materialId = b.id), 0) + "
        "COALESCE((SELECT SUM(m.cents) "
        "FROM project_material_movements relation "
        "JOIN movements m ON m.id = relation.movementId "
        "WHERE relation.materialId = b.id AND NOT EXISTS "
        "(SELECT 1 FROM movement_items linked "
        "JOIN tickets linkedTicket ON linkedTicket.id = linked.ticketId "
        "WHERE linkedTicket.movementId = m.id)), 0), "
        "COALESCE((SELECT COUNT(*) FROM project_item_allocations allocation "
        "WHERE allocation.materialId = b.id), 0) + "
        "COALESCE((SELECT COUNT(*) "
        "FROM project_material_movements relation "
        "WHERE relation.materialId = b.id AND NOT EXISTS "
        "(SELECT 1 FROM movement_items linked "
        "JOIN tickets linkedTicket ON linkedTicket.id = linked.ticketId "
        "WHERE linkedTicket.movementId = relation.movementId)), 0), "
        "b.progress, b.productId, b.totalUnits, "
        "COALESCE(product.unitPriceCents, 0), "
        "COALESCE(b.unit, ''), "
        "COALESCE(product.supplier, '') "
        "FROM project_materials b "
        "LEFT JOIN products product ON product.id = b.productId "
        "WHERE b.projectId = ? ORDER BY b.sortOrder, b.id",
        (projectId,)).fetchall()
    return [(*row[:7], row[4] - row[6], *row[7:]) for row in rows]


def materialRows(connection, projectId):
    records = projectMaterialRows(connection, projectId)
    phaseBudget = None
    phaseSpent = None
    phaseItems = None
    phaseId = None
    totals = {}
    for row in records:
        if isProjectPhase(row[1]):
            if phaseId is not None:
                totals[phaseId] = (phaseBudget, phaseSpent, phaseItems)
            phaseId = row[0]
            phaseBudget = 0
            phaseSpent = row[6]
            phaseItems = row[8]
        elif phaseBudget is not None:
            phaseBudget += row[4]
            phaseSpent += row[6]
            phaseItems += row[8]
    if phaseId is not None:
        totals[phaseId] = (phaseBudget, phaseSpent, phaseItems)
    rows = [Material(
        row[0], projectId, row[1], row[2], row[3], row[4],
        row[5], row[6], row[7], row[8], row[9], row[10],
        row[11], row[12], row[13], row[14])
        for row in records]
    phaseProgress = None
    for material in rows:
        if isProjectPhase(material.name):
            material.budgetCents, material.spentCents, material.itemCount = (
                totals.get(
                    material.identifier,
                    (material.budgetCents, material.spentCents,
                     material.itemCount)))
            material.itemCount = projectMaterialItemCount(
                connection, projectId, material.identifier)
            material.remainingCents = (
                material.budgetCents - material.spentCents)
            phaseProgress = material.progress
        elif phaseProgress is not None:
            material.progress = phaseProgress
            material.status = (
                "Closed" if phaseProgress >= 100 else "Open")
    return rows


def materialChoices(connection, projectId):
    return {
        material.name: material
        for material in materialRows(connection, projectId)}


def assignmentOptions(connection):
    return {row[1]: row[0] for row in projectRows(connection)}
