from movementItems import updateItemValue


def resolveProduct(productCatalog, products, selectedProductId, value):
    if selectedProductId is not None:
        product = next((
            product for product in productCatalog
            if product.identifier == selectedProductId), None)
        if product is not None: return product
    product = products.get(value)
    if product is not None: return product
    matches = [
        product for product in productCatalog
        if product.concept.casefold() == value.casefold()]
    return matches[0] if len(matches) == 1 else None


def applyProduct(item, product):
    item.concept = product.concept
    item.magnitude = product.magnitude
    item.unitPriceCents = product.unitPriceCents
    item.supplier = product.supplier
    item.productId = product.identifier


def findLatestProjectItem(item, items, projectIds):
    candidates = [
        (index, candidate) for index, candidate in enumerate(items)
        if candidate is not item and candidate.projectId in projectIds
        and (item.identifier is None or candidate.identifier != item.identifier)]
    return max(
        candidates,
        key=lambda entry: (
            entry[1].identifier if entry[1].identifier is not None else float("inf"),
            entry[0]),
        default=(None, None))[1]


def assignProject(item, projectId, otherItems):
    item.projectId = projectId
    item.materialId = None


def assignMaterial(item, materialId, otherItems):
    item.materialId = materialId




def updateTicketItemValue(item, column, value):
    updateItemValue(
        item, "concept" if column == "product" else column, value)
