def acceptDuplicates(connection, identifiers):
    with connection:
        connection.executemany("UPDATE movements SET duplicateAccepted = 1 WHERE id = ?", ((identifier,) for identifier in identifiers))
