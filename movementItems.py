from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from parseBankAmount import parseBankAmount
from manageTickets import ensureTicket
from manageSuppliers import normalizeSupplier, saveSupplier


@dataclass
class Item:
    concept: str = ""
    magnitude: str = "units"
    unitPriceCents: int = 0
    units: str = "1"
    projectId: int | None = None
    materialId: int | None = None
    identifier: int | None = None
    supplier: str = ""
    productId: int | None = None
    ticketId: int | None = None

    def totalCents(self):
        try:
            units = Decimal(str(self.units).replace(",", "."))
        except InvalidOperation:
            raise ValueError("Units must be a valid number.") from None
        if not units.is_finite() or units < 0:
            raise ValueError("Units must be zero or greater.")
        return int(
            (Decimal(self.unitPriceCents) * units).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP))


def loadTicketItems(connection, ticketId):
    return loadTicketItemsByIds(connection, [ticketId]).get(
        ticketId, [])


def loadTicketItemsByIds(connection, ticketIds):
    ticketIds = tuple(dict.fromkeys(ticketIds))
    if not ticketIds: return {}
    placeholders = ", ".join("?" for _ in ticketIds)
    items = [
        Item(concept, magnitude, unitPriceCents, units,
             projectId, materialId, identifier, supplier,
             productId, ticketId)
        for identifier, concept, magnitude, unitPriceCents, units,
        projectId, materialId, supplier, productId, ticketId
        in connection.execute(
            "SELECT mi.id, mi.concept, mi.magnitude, "
            "mi.unitPriceCents, mi.units, "
            "COALESCE(mi.projectId, material.projectId), "
            "mi.materialId, mi.supplier, mi.productId, mi.ticketId "
            "FROM movement_items mi "
            "LEFT JOIN project_materials material "
            "ON material.id = mi.materialId "
            f"WHERE mi.ticketId IN ({placeholders}) "
            "ORDER BY mi.ticketId, mi.id",
            ticketIds)]
    itemsByTicket = {ticketId: [] for ticketId in ticketIds}
    for item in items:
        itemsByTicket[item.ticketId].append(item)
    return itemsByTicket


def loadMovementItems(connection, movementId):
    ticket = connection.execute(
        "SELECT id FROM tickets WHERE movementId = ?",
        (movementId,)).fetchone()
    return loadTicketItems(
        connection, ticket[0]) if ticket else []


def saveTicketItems(connection, ticketId, items, autoAssignMaterial=True, variousItem=None,
                    unassignMovementId=None):
    ticket, movementId, normalized = normalizeTicketItems(
        connection, ticketId, items, autoAssignMaterial,
        unassignMovementId)
    writeTicketItems(
        connection, ticketId, ticket, movementId, normalized,
        variousItem, unassignMovementId)






def saveMovementItems(connection, movementId, items):
    if connection.execute(
            "SELECT 1 FROM movements WHERE id = ?",
            (movementId,)).fetchone() is None:
        raise ValueError("The movement no longer exists.")
    saveTicketItems(
        connection, ensureTicket(connection, movementId), items)


def updateItemValue(item, column, value):
    text = str(value).strip()
    if column == "concept":
        if item.concept != text: item.productId = None
        item.concept = text
    elif column == "magnitude": item.magnitude = text
    elif column == "supplier": item.supplier = text
    elif column == "units":
        try:
            units = Decimal(text.replace(",", "."))
        except InvalidOperation:
            raise ValueError("Enter valid units.") from None
        if not units.is_finite() or units < 0:
            raise ValueError("Units must be zero or greater.")
        item.units = str(units)
    elif column == "unitPrice":
        item.unitPriceCents = abs(parseBankAmount(text))
    return item.totalCents()

from persistMovementItems import normalizeTicketItems, writeTicketItems
from bindModuleFunctions import bindModuleFunctions
bindModuleFunctions(globals(), ['normalizeTicketItems', 'writeTicketItems'])
