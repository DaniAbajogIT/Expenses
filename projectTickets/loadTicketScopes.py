from dataclasses import dataclass

from movementItems import Item, loadTicketItemsByIds


@dataclass
class ProjectTicketScope:
    ticketIds: list
    items: list
    label: str


def loadProjectTicketScope(connection, tickets, projectId, materialId):
    project = connection.execute(
        "SELECT name FROM projects WHERE id = ?",
        (projectId,)).fetchone()
    if project is None: return None
    relation = (
        "COALESCE(itemMaterial.projectId, mi.projectId) = ?"
        if materialId is None else
        "EXISTS (SELECT 1 FROM project_item_allocations allocation "
        "WHERE allocation.itemId = mi.id AND allocation.materialId = ?)")
    relationId = projectId if materialId is None else materialId
    itemRows = connection.execute(
        "SELECT t.id, mi.id FROM tickets t "
        "JOIN movement_items mi ON mi.ticketId = t.id "
        "LEFT JOIN project_materials itemMaterial "
        "ON itemMaterial.id = mi.materialId "
        f"WHERE {relation}", (relationId,)).fetchall()
    itemIds = {}
    for ticketId, itemId in itemRows:
        itemIds.setdefault(ticketId, set()).add(itemId)
    direct = "pm.projectId = ?" if materialId is None else "pbm.materialId = ?"
    parameters = (projectId,) if materialId is None else (materialId,)
    directIds = {
        row[0] for row in connection.execute(
            "SELECT DISTINCT t.id FROM tickets t "
            "LEFT JOIN project_movements pm "
            "ON pm.movementId = t.movementId "
            "LEFT JOIN project_material_movements pbm "
            "ON pbm.movementId = t.movementId "
            f"WHERE ({direct}) AND NOT EXISTS "
            "(SELECT 1 FROM movement_items mi "
            "WHERE mi.ticketId = t.id)", parameters)}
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
                projectId=projectId, materialId=materialId,
                ticketId=ticketId, supplier=tickets[ticketId].supplier))
    label = f"Project: {project[0]}"
    if materialId is not None:
        material = connection.execute(
            "SELECT stage FROM project_materials WHERE id = ?",
            (materialId,)).fetchone()
        label = (
            f"Material: {project[0]} / {material[0]}"
            if material else f"Material #{materialId}")
    return ProjectTicketScope(
        ticketIds, items, f"{label} ({len(ticketIds)} tickets)")
