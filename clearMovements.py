def clearMovements(connection):
    with connection:
        connection.execute("DELETE FROM movements")
