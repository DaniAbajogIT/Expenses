def loadCatalogSpending(connection, itemIds=None, includeItems=False):
    parameters = ()
    condition = ""
    if itemIds is not None:
        parameters = tuple(dict.fromkeys(itemIds))
        if not parameters: return [], []
        condition = f"WHERE mi.id IN ({', '.join('?' for _ in parameters)})"
    products = {}
    suppliers = {}
    rows = connection.execute(
        "SELECT mi.id, p.id, COALESCE(p.concept, mi.concept), s.id, "
        "COALESCE(s.name, NULLIF(mi.supplier, ''), 'No supplier'), "
        "mi.totalCents FROM movement_items mi "
        "LEFT JOIN products p ON p.id = mi.productId "
        "LEFT JOIN suppliers s ON s.name = mi.supplier COLLATE NOCASE "
        f"{condition}", parameters)
    for itemId, productId, name, supplierId, supplier, cents in rows:
        key = productId if productId is not None else name.casefold()
        label, amount, identifiers, reference = products.get(key, (name, 0, [], productId))
        identifiers.append(itemId)
        products[key] = (label, amount + cents, identifiers, reference)
        key = supplier.casefold()
        label, amount, identifiers, reference = suppliers.get(key, (supplier, 0, [], supplierId))
        if reference != supplierId: reference = None
        identifiers.append(itemId)
        suppliers[key] = (label, amount + cents, identifiers, reference)
    def sortedRows(values):
        return [(name, amount, tuple(identifiers), reference) if includeItems else (name, amount)
                for name, amount, identifiers, reference in sorted(values, key=lambda row: row[0].casefold())]
    return (
        sortedRows(products.values()), sortedRows(suppliers.values()))
