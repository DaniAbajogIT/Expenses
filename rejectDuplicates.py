def rejectDuplicates(connection, identifiers):
    with connection:
        connection.executemany("UPDATE movements SET duplicateAccepted = 0 WHERE id = ?", ((identifier,) for identifier in identifiers))
