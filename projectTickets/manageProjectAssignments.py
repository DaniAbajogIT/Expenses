def saveMovementProject(
        connection, movementId, projectId=None):
    if projectId and connection.execute(
            "SELECT 1 FROM projects WHERE id = ?",
            (projectId,)).fetchone() is None:
        raise ValueError("The selected project no longer exists.")
    with connection:
        connection.execute(
            "DELETE FROM project_movements WHERE movementId = ?",
            (movementId,))
        connection.execute(
            "DELETE FROM project_material_movements WHERE movementId = ?",
            (movementId,))
        hasItems = connection.execute(
            "SELECT 1 FROM movement_items mi "
            "JOIN tickets t ON t.id = mi.ticketId "
            "WHERE t.movementId = ? LIMIT 1",
            (movementId,)).fetchone() is not None
        if hasItems:
            connection.execute(
                "UPDATE movement_items SET projectId = ?, "
                "materialId = CASE WHEN ? > 0 THEN "
                "(SELECT CASE WHEN COUNT(*) = 1 THEN MIN(id) END "
                "FROM project_materials WHERE projectId = ? "
                "AND productId = movement_items.productId) END "
                "WHERE ticketId = "
                "(SELECT id FROM tickets WHERE movementId = ?)",
                (projectId, projectId or -1, projectId or -1, movementId))
            return
        if projectId is None: return
        movement = connection.execute(
            "SELECT description, cents FROM movements WHERE id = ?",
            (movementId,)).fetchone()
        if movement is None:
            raise ValueError("The movement no longer exists.")
        ticket = connection.execute(
            "SELECT id FROM tickets WHERE movementId = ?",
            (movementId,)).fetchone()
        ticketId = (
            ticket[0] if ticket
            else connection.execute(
                "INSERT INTO tickets (movementId, name) VALUES (?, ?)",
                (movementId, movement[0])).lastrowid)
        cents = abs(movement[1])
        connection.execute(
            "INSERT INTO movement_items "
            "(ticketId, concept, magnitude, unitPriceCents, units, "
            "totalCents, projectId, materialId, supplier, productId) "
            "VALUES (?, 'Cosas', 'units', ?, '1', ?, ?, NULL, '', NULL)",
            (ticketId, cents, cents, projectId))
