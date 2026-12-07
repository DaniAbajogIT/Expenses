from dataclasses import dataclass
from manageSuppliers import normalizeSupplier, saveSupplier


@dataclass
class Ticket:
    identifier: int
    movementId: int | None
    name: str
    supplier: str
    notes: str
    movementDate: str
    movementDescription: str
    movementCents: int
    itemCount: int
    totalCents: int


def ensureTicket(connection, movementId):
    if movementId is None:
        with connection:
            identifier = connection.execute(
                "INSERT INTO tickets (movementId, name) "
                "VALUES (NULL, 'New ticket')").lastrowid
            connection.execute(
                "UPDATE tickets SET name = ? WHERE id = ?",
                (f"Ticket #{identifier}", identifier))
            return identifier
    movement = connection.execute(
        "SELECT description FROM movements WHERE id = ?",
        (movementId,)).fetchone()
    if movement is None:
        raise ValueError("The movement no longer exists.")
    row = connection.execute(
        "SELECT id FROM tickets WHERE movementId = ?",
        (movementId,)).fetchone()
    if row is not None: return row[0]
    with connection:
        return connection.execute(
            "INSERT INTO tickets (movementId, name) VALUES (?, ?)",
            (movementId, movement[0])).lastrowid


def loadTicket(connection, movementId):
    rows = ticketRows(connection, "WHERE t.movementId = ?", (movementId,))
    if not rows: return None
    return rows[0]


def loadTicketById(connection, identifier):
    rows = ticketRows(connection, "WHERE t.id = ?", (identifier,))
    if not rows: return None
    return rows[0]


def ticketRows(connection, condition="", parameters=()):
    return [
        Ticket(*row)
        for row in connection.execute(
            "SELECT t.id, t.movementId, t.name, t.supplier, t.notes, "
            "COALESCE(m.date, ''), "
            "COALESCE(m.description, 'No movement'), "
            "COALESCE(m.cents, 0), "
            "COUNT(mi.id), COALESCE(SUM(mi.totalCents), 0) "
            "FROM tickets t LEFT JOIN movements m "
            "ON m.id = t.movementId "
            "LEFT JOIN movement_items mi ON mi.ticketId = t.id "
            f"{condition} GROUP BY t.id "
            "ORDER BY (m.date IS NULL) DESC, m.date DESC, "
            "t.id DESC", parameters)]


def saveTicket(connection, identifier, name, supplier="", notes=""):
    name = " ".join(name.split())
    if not name: raise ValueError("Enter a ticket name.")
    supplier = normalizeSupplier(supplier)
    if supplier: saveSupplier(connection, supplier)
    with connection:
        if connection.execute(
                "UPDATE tickets SET name = ?, supplier = ?, notes = ? "
                "WHERE id = ?",
                (name, supplier, notes.strip(),
                 identifier)).rowcount != 1:
            raise ValueError("The ticket no longer exists.")
    return identifier


def assignTicketMovement(connection, identifier, movementId):
    ticket = connection.execute(
        "SELECT movementId FROM tickets WHERE id = ?",
        (identifier,)).fetchone()
    movement = connection.execute(
        "SELECT cents, description FROM movements WHERE id = ?",
        (movementId,)).fetchone()
    if ticket is None:
        raise ValueError("The ticket no longer exists.")
    if movement is None:
        raise ValueError("The movement no longer exists.")
    if ticket[0] is not None:
        raise ValueError("The ticket already has a movement.")
    assigned = connection.execute(
        "SELECT id FROM tickets WHERE movementId = ?",
        (movementId,)).fetchone()
    if assigned is not None:
        raise ValueError(
            "The movement already has a ticket. Open that ticket instead.")
    total = connection.execute(
        "SELECT COALESCE(SUM(totalCents), 0) "
        "FROM movement_items WHERE ticketId = ?",
        (identifier,)).fetchone()[0]
    if total > abs(movement[0] or 0):
        raise ValueError(
            "Ticket items cannot exceed the selected movement amount.")
    with connection:
        connection.execute(
            "UPDATE tickets SET movementId = ?, name = ? WHERE id = ?",
            (movementId, movement[1], identifier))
    return identifier


def unassignTicketMovement(connection, identifier, movementId=None):
    with connection:
        ticket = connection.execute(
            "SELECT movementId FROM tickets WHERE id = ?", (identifier,)).fetchone()
        if ticket is None: raise ValueError("The ticket no longer exists.")
        if ticket[0] is None: raise ValueError("This ticket has no movement.")
        if movementId is not None and ticket[0] != movementId:
            raise ValueError("The ticket's movement changed. Refresh and try again.")
        connection.execute("UPDATE tickets SET movementId = NULL WHERE id = ?", (identifier,))


def deleteTicket(connection, identifier):
    with connection:
        if connection.execute(
                "DELETE FROM tickets WHERE id = ?",
                (identifier,)).rowcount != 1:
            raise ValueError("The ticket no longer exists.")
