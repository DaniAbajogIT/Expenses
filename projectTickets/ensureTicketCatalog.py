from manageSuppliers import saveSupplier
from manageProducts import productRows, saveProduct
from formatAmount import formatAmount


def ensureSupplier(connection, name, suppliers):
    if not name: return
    saveSupplier(connection, name)
    if name.casefold() not in {
            supplier.casefold() for supplier in suppliers}:
        suppliers.append(name)
        suppliers.sort(key=str.casefold)


def findMatchingProduct(
        products, concept, magnitude, supplier):
    matches = [
        product for product in products
        if product.concept.casefold() == concept.casefold()
        and product.magnitude.casefold() == magnitude.casefold()]
    supplierMatches = [
        product for product in matches
        if product.supplier.casefold() == supplier.casefold()]
    candidates = supplierMatches or matches
    return candidates[0] if len(candidates) == 1 else None


def saveItemProduct(
        connection, item, identifier=None, updateItems=False):
    productId = saveProduct(
        connection, item.concept, item.magnitude,
        formatAmount(item.unitPriceCents), item.supplier,
        identifier, updateItems, updateItems)
    return next(
        product for product in productRows(connection)
        if product.identifier == productId)
