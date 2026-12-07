from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from formatAmount import formatAmount
from parseBankAmount import parseBankAmount
from manageSuppliers import normalizeSupplier, saveSupplier
from productMaterialLinks import (
    productMaterialUsageRows, recalculateProductMaterialBudgets,
    updateAutomaticMaterialBudgets)


@dataclass
class Product:
    name: str
    magnitude: str = "units"
    unitPriceCents: int = 0
    supplier: str = ""
    identifier: int | None = None

    @property
    def concept(self):
        return self.name


def productRows(connection):
    return [
        Product(concept, magnitude, unitPriceCents, supplier, identifier)
        for identifier, concept, magnitude, unitPriceCents, supplier
        in connection.execute(
            "SELECT id, concept, magnitude, unitPriceCents, supplier "
            "FROM products ORDER BY lower(concept), "
            "lower(supplier), unitPriceCents, id")]


def uniqueProductName(connection, name, identifier=None):
    match = re.fullmatch(r"(.*) v(\d+)", name, re.IGNORECASE)
    root = match.group(1) if match else name
    number = int(match.group(2)) + 1 if match else 2
    candidate = name
    while connection.execute(
            "SELECT 1 FROM products "
            "WHERE concept = ? COLLATE NOCASE AND id != ?",
            (candidate, identifier or -1)).fetchone():
        candidate = f"{root} v{number}"
        number += 1
    return candidate


def saveProduct(
        connection, name, magnitude, unitPrice, supplier="",
        identifier=None, updateItems=False, updateMaterials=None):
    name = " ".join(name.split())
    magnitude = " ".join(magnitude.split()) or "units"
    supplier = normalizeSupplier(supplier)
    if not name: raise ValueError("Enter a product name.")
    name = uniqueProductName(connection, name, identifier)
    if supplier: saveSupplier(connection, supplier)
    price = abs(parseBankAmount(unitPrice))
    with connection:
        if identifier is None:
            return connection.execute(
                "INSERT INTO products "
                "(concept, magnitude, unitPriceCents, supplier) "
                "VALUES (?, ?, ?, ?)",
                (name, magnitude, price, supplier)).lastrowid
        if connection.execute(
                "UPDATE products SET concept = ?, magnitude = ?, "
                "unitPriceCents = ?, supplier = ? WHERE id = ?",
                (name, magnitude, price, supplier, identifier)
        ).rowcount != 1:
            raise ValueError("The product no longer exists.")
        if updateItems:
            updateProductItems(
                connection, identifier, name, magnitude,
                price, supplier)
        if updateMaterials is not False:
            updateAutomaticMaterialBudgets(
                connection, identifier, magnitude, price, name)
    return identifier


def productUsageRows(connection, identifier):
    return connection.execute(
        "SELECT mi.id, COALESCE(m.date, ''), t.name, "
        "mi.concept, mi.units, "
        "mi.unitPriceCents, mi.totalCents, "
        "COALESCE(p.name, materialProject.name), material.stage, "
        "mi.magnitude, mi.supplier, "
        "COALESCE((SELECT SUM(ticketItem.totalCents) "
        "FROM movement_items ticketItem "
        "WHERE ticketItem.ticketId = t.id), 0), "
        "ABS(COALESCE(m.cents, 0)), m.id "
        "FROM movement_items mi JOIN tickets t ON t.id = mi.ticketId "
        "LEFT JOIN movements m ON m.id = t.movementId "
        "LEFT JOIN projects p ON p.id = mi.projectId "
        "LEFT JOIN project_materials material "
        "ON material.id = mi.materialId "
        "LEFT JOIN projects materialProject "
        "ON materialProject.id = material.projectId "
        "WHERE mi.productId = ? "
        "ORDER BY m.date DESC, t.id DESC, mi.id",
        (identifier,)).fetchall()


def updateProductItems(
        connection, identifier, name, magnitude, price, supplier):
    usages = connection.execute(
        "SELECT id, ticketId, units FROM movement_items "
        "WHERE productId = ?", (identifier,)).fetchall()
    updatedTotals = {}
    for itemId, ticketId, units in usages:
        try:
            quantity = Decimal(str(units).replace(",", "."))
        except InvalidOperation:
            raise ValueError("A linked item has invalid units.") from None
        if not quantity.is_finite() or quantity < 0:
            raise ValueError("A linked item has invalid units.")
        total = int(
            (Decimal(price) * quantity).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP))
        updatedTotals[itemId] = total
    for ticketId in {
            ticketId for _, ticketId, _ in usages}:
        movement = connection.execute(
            "SELECT ABS(COALESCE(m.cents, 0)) FROM tickets t "
            "LEFT JOIN movements m ON m.id = t.movementId "
            "WHERE t.id = ?", (ticketId,)).fetchone()
        if movement is None or movement[0] == 0: continue
        proposed = connection.execute(
            "SELECT id, totalCents FROM movement_items "
            "WHERE ticketId = ?", (ticketId,)).fetchall()
        total = sum(
            updatedTotals.get(itemId, cents)
            for itemId, cents in proposed)
        if total > movement[0]:
            raise ValueError(
                "Updating this product would exceed "
                "the movement amount of an affected ticket.")
    for itemId, _, units in usages:
        total = updatedTotals[itemId]
        connection.execute(
            "UPDATE movement_items SET concept = ?, magnitude = ?, "
            "unitPriceCents = ?, totalCents = ?, supplier = ? "
            "WHERE id = ?",
            (name, magnitude, price, total, supplier, itemId))


def deleteProduct(connection, identifier):
    deleteProducts(connection, [identifier])


def deleteProducts(connection, identifiers):
    identifiers = tuple(identifiers)
    if not identifiers: return 0
    with connection:
        connection.executemany(
            "UPDATE movement_items SET concept = 'Unknown', "
            "productId = -1 "
            "WHERE productId = ?",
            ((identifier,) for identifier in identifiers))
        connection.executemany(
            "UPDATE project_materials SET productId = NULL "
            "WHERE productId = ?",
            ((identifier,) for identifier in identifiers))
        deleted = sum(
            connection.execute(
                "DELETE FROM products WHERE id = ?",
                (identifier,)).rowcount
            for identifier in identifiers)
        if deleted != len(identifiers):
            raise ValueError("The product no longer exists.")
    return deleted


def productChoiceLabel(product):
    return (
        f"{product.name} | {formatAmount(product.unitPriceCents)}"
        f" | {product.supplier or 'No supplier'}"
        f" | {product.magnitude}")


def productChoices(products):
    return {
        productChoiceLabel(product): product
        for product in products}
