def normalizeTicketItems(
        connection, ticketId, items, autoAssignMaterial,
        unassignMovementId):
    ticket = connection.execute(
        "SELECT t.movementId, m.cents FROM tickets t "
        "LEFT JOIN movements m ON m.id = t.movementId "
        "WHERE t.id = ?",
        (ticketId,)).fetchone()
    if ticket is None:
        raise ValueError("The ticket no longer exists.")
    if unassignMovementId is not None and ticket[0] != unassignMovementId:
        raise ValueError("The ticket's movement changed. Refresh and try again.")
    movementId = ticket[0]
    normalized = []
    for item in items:
        concept = " ".join(item.concept.split())
        if not concept:
            raise ValueError("Every item must have a concept.")
        units = Decimal(str(item.units).replace(",", "."))
        if not units.is_finite() or units < 0:
            raise ValueError("Units must be zero or greater.")
        item.totalCents()
        if item.projectId and item.projectId > 0 and connection.execute(
                "SELECT 1 FROM projects WHERE id = ?",
                (item.projectId,)).fetchone() is None:
            raise ValueError("A selected project no longer exists.")
        productId = item.productId
        if productId in (None, -1) and item.concept:
            matches = connection.execute(
                "SELECT id FROM products WHERE concept = ? COLLATE NOCASE",
                (item.concept,)).fetchall()
            if len(matches) == 1: productId = matches[0][0]
        if (autoAssignMaterial and item.materialId is None and item.projectId
                and item.projectId > 0 and productId):
            matches = connection.execute(
                "SELECT id FROM project_materials "
                "WHERE projectId = ? AND productId = ?",
                (item.projectId, productId)).fetchall()
            item.materialId = matches[0][0] if len(matches) == 1 else None
        elif item.projectId is None:
            item.materialId = None
        if item.materialId and item.materialId > 0:
            materialProject = connection.execute(
                "SELECT projectId FROM project_materials WHERE id = ?",
                (item.materialId,)).fetchone()
            if materialProject is None:
                raise ValueError("A selected material no longer exists.")
            if item.projectId not in (None, materialProject[0]):
                raise ValueError(
                    "The selected material belongs to another project.")
        supplier = normalizeSupplier(item.supplier)
        normalized.append((
            item,
            ticketId, concept, " ".join(item.magnitude.split()),
            abs(item.unitPriceCents), str(units), item.totalCents(),
            item.projectId,
            item.materialId,
            supplier, productId))
    itemTotal = sum(row[6] for row in normalized)
    if ticket[0] is not None and unassignMovementId is None and itemTotal > abs(ticket[1] or 0):
        raise ValueError(
            "Ticket items cannot exceed the movement amount.")
    for row in normalized:
        supplier = row[9]
        if supplier: saveSupplier(connection, supplier)
    return ticket, movementId, normalized


def writeTicketItems(
        connection, ticketId, ticket, movementId, normalized,
        variousItem, unassignMovementId):
    with connection:
        if unassignMovementId is not None:
            changed = connection.execute(
                "UPDATE tickets SET movementId = NULL WHERE id = ? AND movementId = ?",
                (ticketId, unassignMovementId)).rowcount
            if changed != 1: raise ValueError("The ticket's movement changed. Refresh and try again.")
            movementId = None
        existingIds = {
            row[0] for row in connection.execute(
                "SELECT id FROM movement_items WHERE ticketId = ?",
                (ticketId,))}
        savedIds = set()
        for values in normalized:
            item = values[0]
            rowValues = values[1:]
            if item.identifier in existingIds:
                connection.execute(
                    "UPDATE movement_items SET concept = ?, "
                    "magnitude = ?, unitPriceCents = ?, units = ?, "
                    "totalCents = ?, projectId = ?, materialId = ?, "
                    "supplier = ?, productId = ? WHERE id = ? "
                    "AND ticketId = ?",
                    (*rowValues[1:], item.identifier, ticketId))
                savedIds.add(item.identifier)
                continue
            item.identifier = connection.execute(
                "INSERT INTO movement_items "
                "(ticketId, concept, magnitude, unitPriceCents, units, "
                "totalCents, projectId, materialId, supplier, productId) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                rowValues).lastrowid
            savedIds.add(item.identifier)
            if item is variousItem:
                various = connection.execute(
                    "SELECT id FROM project_materials WHERE projectId = ? "
                    "AND stage = 'Varios' COLLATE NOCASE", (item.projectId,)).fetchall()
                if len(various) != 1:
                    raise ValueError("The Varios material is no longer available.")
                item.materialId = various[0][0]
                connection.execute(
                    "UPDATE movement_items SET materialId = ? WHERE id = ?",
                    (item.materialId, item.identifier))
        connection.executemany(
            "DELETE FROM movement_items WHERE id = ?",
            ((identifier,) for identifier in existingIds - savedIds))
        if normalized:
            connection.execute(
                "DELETE FROM project_material_movements "
                "WHERE movementId = ?", (movementId,))
            connection.execute(
                "DELETE FROM project_movements "
                "WHERE movementId = ?", (movementId,))
