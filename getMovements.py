def getMovements(connection):
    return connection.execute(
        "SELECT id, date, type, description, cents, account FROM movements ORDER BY date DESC, id DESC"
    ).fetchall()
