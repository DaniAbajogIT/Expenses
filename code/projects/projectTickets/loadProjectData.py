from dataclasses import dataclass


PROJECT_STATUSES = ("Planned", "In progress", "On hold", "Done")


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
    totals = {
        projectId: (budget, weighted, count, progress)
        for projectId, budget, weighted, count, progress in connection.execute(
            "SELECT projectId, SUM(budgetCents), SUM(budgetCents * progress), "
            "COUNT(*), SUM(progress) FROM project_materials GROUP BY projectId")}
    result = []
    for identifier, name, estimated, status, _, spent, lines, days in rows:
        budget, weighted, count, progress = totals.get(identifier, (0, 0, 0, 0))
        value = weighted / budget if budget else progress / count if count else 0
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
    return [Material(
        row[0], projectId, row[1], row[2], row[3], row[4],
        row[5], row[6], row[7], row[8], row[9], row[10],
        row[11], row[12], row[13], row[14])
        for row in projectMaterialRows(connection, projectId)]


def materialChoices(connection, projectId):
    return {
        material.name: material
        for material in materialRows(connection, projectId)}


def assignmentOptions(connection):
    return {row[1]: row[0] for row in projectRows(connection)}
