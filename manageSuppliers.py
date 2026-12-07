def normalizeSupplier(name):
    return " ".join(str(name).split())


def saveSupplier(connection, name, identifier=None):
    name = normalizeSupplier(name)
    if not name: raise ValueError("Enter a supplier name.")
    with connection:
        existing = connection.execute(
            "SELECT id FROM suppliers WHERE name = ? COLLATE NOCASE",
            (name,)).fetchone()
        if identifier is None:
            if existing is not None: return existing[0]
            return connection.execute(
                "INSERT INTO suppliers (name) VALUES (?)",
                (name,)).lastrowid
        if existing is not None and existing[0] != identifier:
            raise ValueError("That supplier already exists.")
        previous = connection.execute(
            "SELECT name FROM suppliers WHERE id = ?",
            (identifier,)).fetchone()
        if previous is None:
            raise ValueError("The supplier no longer exists.")
        if connection.execute(
                "UPDATE suppliers SET name = ? WHERE id = ?",
                (name, identifier)).rowcount != 1:
            raise ValueError("The supplier no longer exists.")
        for table in ("products", "tickets", "movement_items"):
            connection.execute(
                f"UPDATE {table} SET supplier = ? "
                "WHERE supplier = ? COLLATE NOCASE",
                (name, previous[0]))
    return identifier


def deleteSupplier(connection, identifier):
    supplier = connection.execute(
        "SELECT name FROM suppliers WHERE id = ?",
        (identifier,)).fetchone()
    if supplier is None:
        raise ValueError("The supplier no longer exists.")
    with connection:
        connection.execute(
            "UPDATE products SET supplier = 'Unknown' "
            "WHERE supplier = ? COLLATE NOCASE", (supplier[0],))
        connection.execute(
            "UPDATE tickets SET supplier = 'Unknown' "
            "WHERE supplier = ? COLLATE NOCASE", (supplier[0],))
        connection.execute(
            "UPDATE movement_items SET supplier = 'Unknown' "
            "WHERE supplier = ? COLLATE NOCASE", (supplier[0],))
        if connection.execute(
                "DELETE FROM suppliers WHERE id = ?",
                (identifier,)).rowcount != 1:
            raise ValueError("The supplier no longer exists.")


def supplierNames(connection):
    return [
        row[0] for row in connection.execute(
            "SELECT name FROM suppliers ORDER BY lower(name), name")]


def supplierRows(connection):
    return connection.execute(
        "SELECT s.id, s.name, "
        "(SELECT COUNT(*) FROM products p "
        "WHERE p.supplier = s.name COLLATE NOCASE), "
        "(SELECT COUNT(*) FROM tickets t "
        "WHERE t.supplier = s.name COLLATE NOCASE), "
        "(SELECT COUNT(*) FROM movement_items mi "
        "WHERE mi.supplier = s.name COLLATE NOCASE), "
        "COALESCE((SELECT SUM(mi.totalCents) FROM movement_items mi "
        "WHERE mi.supplier = s.name COLLATE NOCASE), 0) "
        "FROM suppliers s ORDER BY lower(s.name), s.name").fetchall()
