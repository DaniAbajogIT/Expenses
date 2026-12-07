def deleteMovements(connection, identifiers):
    with connection:
        connection.executemany("DELETE FROM movements WHERE id = ?", ((identifier,) for identifier in identifiers))
