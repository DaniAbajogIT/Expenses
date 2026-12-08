from dataclasses import dataclass

from movementItems import Item, loadTicketItemsByIds


@dataclass
class ProjectTicketScope:
    ticketIds: list
    items: list
    label: str


def projectMaterialScopeIds(connection, projectId, materialId):
    rows = connection.execute(
        "SELECT id, stage FROM project_materials "
        "WHERE projectId = ? ORDER BY sortOrder, id",
        (projectId,)).fetchall()
    index = next(
        (index for index, row in enumerate(rows)
         if row[0] == materialId), None)
    if index is None: return []
    if not rows[index][1].isupper(): return [materialId]
    identifiers = []
    for identifier, name in rows[index:]:
        if identifiers and name.isupper(): break
        identifiers.append(identifier)
    return identifiers


def projectMaterialItemCount(connection, projectId, materialId):
    materialIds = projectMaterialScopeIds(
        connection, projectId, materialId)
    if not materialIds: return 0
    placeholders = ", ".join("?" for _ in materialIds)
    parameters = (*materialIds, *materialIds)
    itemCount = connection.execute(
        "SELECT COUNT(DISTINCT mi.id) FROM movement_items mi "
        f"WHERE mi.materialId IN ({placeholders}) OR EXISTS "
        "(SELECT 1 FROM project_item_allocations allocation "
        "WHERE allocation.itemId = mi.id "
        f"AND allocation.materialId IN ({placeholders}))",
        parameters).fetchone()[0]
    directCount = connection.execute(
        "SELECT COUNT(DISTINCT relation.movementId) "
        "FROM project_material_movements relation "
        "JOIN tickets ticket ON ticket.movementId = relation.movementId "
        f"WHERE relation.materialId IN ({placeholders}) "
        "AND NOT EXISTS (SELECT 1 FROM movement_items item "
        "WHERE item.ticketId = ticket.id)",
        materialIds).fetchone()[0]
    return itemCount + directCount


def loadProjectTicketScope(connection, tickets, projectId, materialId):
    project = connection.execute(
        "SELECT name FROM projects WHERE id = ?",
        (projectId,)).fetchone()
    if project is None: return None
    materialIds = (
        [] if materialId is None else
        projectMaterialScopeIds(connection, projectId, materialId))
    placeholders = ", ".join("?" for _ in materialIds)
    relation = (
        "COALESCE(itemMaterial.projectId, mi.projectId) = ?"
        if materialId is None else
        f"(mi.materialId IN ({placeholders}) OR EXISTS "
        "(SELECT 1 FROM project_item_allocations allocation "
        f"WHERE allocation.itemId = mi.id "
        f"AND allocation.materialId IN ({placeholders})))"
        if materialIds else "0")
    parameters = (
        (projectId,) if materialId is None
        else (*materialIds, *materialIds))
    itemRows = connection.execute(
        "SELECT t.id, mi.id FROM tickets t "
        "JOIN movement_items mi ON mi.ticketId = t.id "
        "LEFT JOIN project_materials itemMaterial "
        "ON itemMaterial.id = mi.materialId "
        f"WHERE {relation}", parameters).fetchall()
    itemIds = {}
    for ticketId, itemId in itemRows:
        itemIds.setdefault(ticketId, set()).add(itemId)
    direct = (
        "pm.projectId = ?"
        if materialId is None else
        f"pbm.materialId IN ({placeholders})"
        if materialIds else "0")
    parameters = (
        (projectId,) if materialId is None else tuple(materialIds))
    directRows = connection.execute(
            "SELECT DISTINCT t.id, pbm.materialId FROM tickets t "
            "LEFT JOIN project_movements pm "
            "ON pm.movementId = t.movementId "
            "LEFT JOIN project_material_movements pbm "
            "ON pbm.movementId = t.movementId "
            f"WHERE ({direct}) AND NOT EXISTS "
            "(SELECT 1 FROM movement_items mi "
            "WHERE mi.ticketId = t.id)", parameters).fetchall()
    directIds = {row[0] for row in directRows}
    directMaterials = {row[0]: row[1] for row in directRows}
    for ticketId in directIds: itemIds.setdefault(ticketId, set())
    ticketIds = [
        ticketId for ticketId in tickets
        if ticketId in itemIds]
    items = []
    itemsByTicket = loadTicketItemsByIds(
        connection, ticketIds)
    for ticketId in ticketIds:
        items.extend(
            item for item in itemsByTicket[ticketId]
            if item.identifier in itemIds[ticketId])
        if ticketId in directIds:
            items.append(Item(
                projectId=projectId,
                materialId=directMaterials[ticketId],
                ticketId=ticketId, supplier=tickets[ticketId].supplier))
    label = f"Project: {project[0]}"
    if materialId is not None:
        material = connection.execute(
            "SELECT stage FROM project_materials WHERE id = ?",
            (materialId,)).fetchone()
        kind = "Phase" if material and material[0].isupper() else "Material"
        label = (
            f"{kind}: {project[0]} / {material[0]}"
            if material else f"{kind} #{materialId}")
    return ProjectTicketScope(
        ticketIds, items, f"{label} ({len(ticketIds)} tickets)")
