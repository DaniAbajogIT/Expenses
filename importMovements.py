from parseMovement import parseMovement


def importMovements(connection, rows, zeroTypes=None):
    zeroTypes = zeroTypes or {}
    movements = [parseMovement(row, zeroTypes.get(row[0])) for row in rows]
    with connection:
        if not connection.in_transaction: connection.execute("BEGIN IMMEDIATE")
        unique = {movement[:4] for movement in movements}
        known = set()
        keys = list(unique)
        for start in range(0, len(keys), 150):
            batch = keys[start:start + 150]
            placeholders = ",".join(["(?, ?, ?, ?)"] * len(batch))
            values = [value for key in batch for value in key]
            known.update(connection.execute(
                "SELECT date, type, description, cents FROM movements "
                f"WHERE (date, type, description, cents) IN "
                f"({placeholders})", values))
        incoming = set()
        values = []
        for movement in movements:
            duplicateKey = movement[:4]
            values.append((*movement, int(
                duplicateKey not in known
                and duplicateKey not in incoming)))
            incoming.add(duplicateKey)
        connection.executemany(
            "INSERT INTO movements (date, type, description, cents, account, duplicateAccepted) VALUES (?, ?, ?, ?, ?, ?)",
            values,
        )
    return len(movements)
