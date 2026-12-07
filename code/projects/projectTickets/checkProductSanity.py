def findProductInconsistencies(connection):
    issues = []
    rows = connection.execute(
        "SELECT mi.id, COALESCE(m.date, ''), t.name, mi.productId, "
        "p.concept, p.magnitude, p.unitPriceCents, p.supplier, "
        "mi.concept, mi.magnitude, mi.unitPriceCents, mi.supplier "
        "FROM movement_items mi "
        "JOIN tickets t ON t.id = mi.ticketId "
        "LEFT JOIN movements m ON m.id = t.movementId "
        "LEFT JOIN products p ON p.id = mi.productId "
        "OR ((mi.productId IS NULL OR mi.productId <= 0) "
        "AND p.concept = mi.concept COLLATE NOCASE) "
        "WHERE (mi.productId IS NOT NULL AND mi.productId > 0) "
        "OR p.id IS NOT NULL "
        "ORDER BY m.date DESC, t.id DESC, mi.id").fetchall()
    for itemId, date, ticket, productId, name, magnitude, price, \
            supplier, itemName, itemMagnitude, itemPrice, \
            itemSupplier in rows:
        if name is None:
            issues.append((
                date, ticket, f"Item #{itemId}",
                "Missing product",
                f"Product #{productId}", ""))
            continue
        for field, current, expected in (
                ("Product", itemName, name),
                ("Unit", itemMagnitude, magnitude),
                ("Price / unit", itemPrice, price),
                ("Supplier", itemSupplier, supplier)):
            if current == expected: continue
            issues.append((
                date, ticket, name, field,
                str(current or ""), str(expected or "")))
    for name, identifiers in connection.execute(
            "SELECT lower(concept), group_concat(id) "
            "FROM products GROUP BY lower(concept) HAVING COUNT(*) > 1"):
        issues.append((
            "", "Catalog", name, "Duplicate product",
            identifiers or "", "One catalog product"))
    return issues
